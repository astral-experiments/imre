//! Read-only observations of typed sequence parameters.

use ruff_python_ast::visitor::{Visitor, walk_comprehension, walk_expr, walk_stmt};

use super::*;
use std::result::Result;

/// Returns whether these reads can use an exact tuple through the same item contract.
pub(super) fn check_reads(
    function: &ast::StmtFunctionDef,
    parameter: &str,
    empty_tuple_default: bool,
    graph: &SourceGraph,
    module: ModuleId,
    source: &str,
) -> Result<bool, String> {
    let mut reads = Reads {
        parameter,
        access: if empty_tuple_default {
            Access::DefaultSequence
        } else {
            Access::Sequence
        },
        tuple_reads: !empty_tuple_default,
        graph,
        module,
        allowed: HashSet::new(),
        invalid: None,
    };
    reads.visit_body(&function.body);
    if let Some(expr) = reads.invalid {
        Err(diagnostic_message(
            source,
            expr,
            if empty_tuple_default {
                "a Sequence parameter with an empty tuple default supports iteration, map(str, ...), and len"
            } else {
                "a Sequence parameter supports iteration, map(str, ...), len, and read-only indexing"
            },
        ))
    } else {
        Ok(reads.tuple_reads)
    }
}

/// Forwarding a bound pack can borrow it if the callee cannot observe its identity.
pub(super) fn pack_layout(
    function: &ast::StmtFunctionDef,
    parameter: &str,
    element: Type,
    types: &Types,
    graph: &SourceGraph,
    module: ModuleId,
    source: &str,
) -> Result<Type, String> {
    let (access, ty) = if element == Type::ObjectValue {
        // The native percent formatter consumes a list of tagged objects.
        (Access::ObjectPack, types.list(element))
    } else {
        (Access::TuplePack, types.var_tuple(element))
    };
    let mut reads = Reads {
        parameter,
        access,
        tuple_reads: false,
        graph,
        module,
        allowed: HashSet::new(),
        invalid: None,
    };
    reads.visit_body(&function.body);
    if let Some(expr) = reads.invalid {
        Err(diagnostic_message(
            source,
            expr,
            match reads.access {
                Access::TuplePack => {
                    "a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len"
                }
                _ => {
                    "a variadic object parameter supports truth tests, iteration, expansion, and len"
                }
            },
        ))
    } else {
        Ok(ty)
    }
}

enum Access {
    Sequence,
    DefaultSequence,
    TuplePack,
    ObjectPack,
}

struct Reads<'a, 'ast> {
    parameter: &'a str,
    access: Access,
    tuple_reads: bool,
    graph: &'a SourceGraph,
    module: ModuleId,
    allowed: HashSet<TextRange>,
    invalid: Option<&'ast ast::Expr>,
}

impl Reads<'_, '_> {
    fn pack(&self) -> bool {
        matches!(self.access, Access::TuplePack | Access::ObjectPack)
    }

    fn condition(&mut self, test: &ast::Expr) {
        if !self.pack() {
            return;
        }
        if let ast::Expr::BoolOp(op) = test {
            for value in &op.values {
                self.condition(value);
            }
        } else {
            self.allow(test);
        }
    }

    fn allow(&mut self, expr: &ast::Expr) -> bool {
        if matches!(expr, ast::Expr::Name(name) if name.id == self.parameter) {
            self.allowed.insert(expr.range());
            true
        } else {
            false
        }
    }
}

impl<'ast> Visitor<'ast> for Reads<'_, 'ast> {
    fn visit_stmt(&mut self, stmt: &'ast ast::Stmt) {
        if let ast::Stmt::FunctionDef(nested) = stmt
            && !comprehensions::function_reads(nested).contains(self.parameter)
        {
            // Defaults belong to the enclosing scope even when the body
            // binds its own local with the outer parameter's spelling.
            self.visit_parameters(&nested.parameters);
            return;
        }
        match stmt {
            ast::Stmt::For(loop_) => {
                self.allow(&loop_.iter);
            }
            ast::Stmt::While(s) => self.condition(&s.test),
            ast::Stmt::Assert(s) => self.condition(&s.test),
            ast::Stmt::If(s) => {
                self.condition(&s.test);
                for test in s
                    .elif_else_clauses
                    .iter()
                    .filter_map(|clause| clause.test.as_ref())
                {
                    self.condition(test);
                }
            }
            ast::Stmt::Match(s) => {
                for guard in s.cases.iter().filter_map(|case| case.guard.as_ref()) {
                    self.condition(guard);
                }
            }
            _ => {}
        }
        walk_stmt(self, stmt);
    }

    fn visit_comprehension(&mut self, clause: &'ast ast::Comprehension) {
        self.allow(&clause.iter);
        for test in &clause.ifs {
            self.condition(test);
        }
        walk_comprehension(self, clause);
    }

    fn visit_expr(&mut self, expr: &'ast ast::Expr) {
        if let Some(plan) = imre_ast::comprehension::Plan::from_expr(expr)
            && plan.binds_name(self.parameter)
        {
            self.allow(plan.outer);
            self.visit_expr(plan.outer);
            return;
        }
        if let ast::Expr::Lambda(lambda) = expr
            && !function_scope::expression_reads(expr).contains(self.parameter)
        {
            if let Some(parameters) = &lambda.parameters {
                self.visit_parameters(parameters);
            }
            return;
        }
        match expr {
            ast::Expr::If(s) => self.condition(&s.test),
            ast::Expr::UnaryOp(s) if s.op == ast::UnaryOp::Not => self.condition(&s.operand),
            ast::Expr::Call(call)
                if self.pack()
                    && self.graph.reads_builtin(self.module, &call.func, "bool")
                    && let [arg] = call.arguments.args.as_ref() =>
            {
                self.condition(arg);
            }
            ast::Expr::BinOp(binary) if self.pack() && binary.op == ast::Operator::Mod => {
                self.allow(&binary.right);
            }
            ast::Expr::Starred(star) if self.pack() && star.ctx == ast::ExprContext::Load => {
                self.allow(&star.value);
            }
            ast::Expr::Name(name)
                if name.id == self.parameter && !self.allowed.remove(&expr.range()) =>
            {
                self.invalid.get_or_insert(expr);
            }
            ast::Expr::Subscript(subscript)
                if subscript.ctx == ast::ExprContext::Load
                    && matches!(self.access, Access::TuplePack)
                    && !subscript.slice.is_slice_expr() =>
            {
                self.allow(&subscript.value);
            }
            ast::Expr::Subscript(subscript)
                if subscript.ctx == ast::ExprContext::Load
                    && matches!(self.access, Access::Sequence) =>
            {
                if self.allow(&subscript.value) && self.tuple_reads {
                    // An integer read returns the declared item. A slice exposes the container.
                    self.tuple_reads = self
                        .graph
                        .session
                        .operand_types(self.module)
                        .scalar_type(&subscript.slice)
                        == Some(Type::Int);
                }
            }
            ast::Expr::Call(call)
                if self.graph.resolve(self.module, &call.func)
                    == Some(Binding::Intrinsic(Intrinsic::Ndiff)) =>
            {
                for arg in &call.arguments.args {
                    if self.allow(arg) {
                        self.tuple_reads = false;
                    }
                }
            }
            ast::Expr::Call(call)
                if self.graph.reads_builtin(self.module, &call.func, "len")
                    && let [arg] = call.arguments.args.as_ref()
                    && self.allow(arg) =>
            {
                self.tuple_reads &= !self.graph.mutable_builtin_len;
            }
            ast::Expr::Call(call)
                if self.graph.reads_builtin(self.module, &call.func, "map")
                    && let [convert, arg] = call.arguments.args.as_ref()
                    && self.graph.reads_builtin(self.module, convert, "str")
                    && self.allow(arg) =>
            {
                self.tuple_reads = false;
            }
            _ => {}
        }
        walk_expr(self, expr);
    }
}

#[cfg(test)]
mod tests {
    use crate::check;

    #[test]
    fn shadowing_still_checks_outer_iterables_and_free_captures() {
        let prefix = "from typing import Sequence\ndef mutate(values: list[int]) -> list[int]:\n    values.append(3)\n    return values\ndef use(xs: Sequence[int]) -> list[int]:\n";
        for body in [
            "    return [xs for xs in mutate(xs)]\n",
            "    def inner() -> list[int]:\n        return mutate(xs)\n    return inner()\n",
        ] {
            assert!(
                check(&format!("{prefix}{body}"))
                    .unwrap_err()
                    .contains("a Sequence parameter supports")
            );
        }
    }
}
