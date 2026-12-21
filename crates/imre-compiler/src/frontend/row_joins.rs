//! A direct join can render checked integer fields without collecting strings.

use super::*;

pub(super) struct RowJoin<'a> {
    pub separator: &'a Expr,
    pub call: &'a ast::ExprCall,
    pub result: Option<Expr>,
}

pub(super) enum Candidate {
    Bytes(Expr),
    Ints(Expr),
    Mixed(Vec<Expr>),
}

/// Only elide a slice immediately consumed by decimal formatting. The
/// separator, source and bounds must still evaluate once, in that order.
fn decimal_join(separator: Expr, bytes: Expr, bound: Type) -> Expr {
    let unit_step = |step: &Expr| {
        crate::ir::omitted(step)
            || matches!(&step.kind, ExprKind::Present(n) if n.tagged_integer_literal() == Some(1))
    };
    let args = match bytes.kind {
        ExprKind::Builtin(Builtin::Slice, mut parts) if unit_step(&parts[3]) => {
            parts.pop();
            parts.insert(0, separator);
            parts
        }
        _ => vec![separator, bytes, Expr::absent(bound), Expr::absent(bound)],
    };
    Expr {
        ty: Type::Str,
        kind: ExprKind::Builtin(Builtin::JoinDecimalBytes, args),
    }
}

impl Checker<'_> {
    /// Scalar lowering erases casts and lone f-string fields. Preserve the
    /// span of the operation inside them that actually formats the integer.
    fn row_conversion_origin(&mut self, mut expr: &ast::Expr) -> ir::FixedOrigin {
        let mut range = expr.range();
        let mut origin = loop {
            match expr {
                ast::Expr::Call(call) => {
                    if self.resolve(&call.func) == Some(Binding::Intrinsic(Intrinsic::Cast))
                        && let [_, value] = call.arguments.args.as_ref()
                    {
                        expr = value;
                    } else if self.unshadowed_builtin(&call.func, "str") {
                        break self.call_origin(call);
                    } else {
                        break self.fixed_origin(range, None);
                    }
                }
                ast::Expr::FString(f) => {
                    let Some(field) = f
                        .value
                        .elements()
                        .find_map(|element| element.as_interpolation())
                    else {
                        break self.fixed_origin(range, None);
                    };
                    range = field.range();
                    expr = &field.expression;
                }
                _ => break self.fixed_origin(range, None),
            }
        };
        origin.frame = Arc::new(ir::FixedFrame {
            filename: origin.frame.filename.clone(),
            function: ast::name::Name::new_static("<genexpr>"),
        });
        origin
    }

    pub(super) fn row_input(&mut self, source: &ast::Expr) -> Result<Iteration, String> {
        // This literal doesn't escape to module storage. Infer its element
        // layout as we would for a function-local list.
        if self.module_scope
            && let ast::Expr::List(list) = source
        {
            let value = self.inferred_list(list, true)?;
            self.iteration_value(value, false, source)
        } else {
            self.expansion_input(source, None)
        }
    }

    pub(super) fn join_candidate(&self, input: &Iteration) -> Option<Candidate> {
        if self.graph.plain_native {
            return None;
        }
        let Iteration::Container {
            iterable,
            items: false,
        } = input
        else {
            return None;
        };
        match iterable.ty {
            Type::Bytes | Type::ByteArray => Some(Candidate::Bytes(iterable.clone())),
            Type::ListInt => Some(Candidate::Ints(iterable.clone())),
            _ => {
                let ExprKind::List(items) = &iterable.kind else {
                    return None;
                };
                if !(2..=ir::STACK_USE_GUIDELINE).contains(&items.len())
                    || self.types.element(iterable.ty) != Some(self.types.string_or_int())
                {
                    return None;
                }
                let mut fields = Vec::with_capacity(items.len());
                for item in items {
                    let ExprKind::Builtin(Builtin::UnionInject, args) = &item.kind else {
                        return None;
                    };
                    let [field] = args.as_slice() else {
                        return None;
                    };
                    if !matches!(field.ty, Type::Str | Type::Int) {
                        return None;
                    }
                    fields.push(field.clone());
                }
                // Nonempty decimal digits prevent concat from returning a
                // sole nonempty string input by identity.
                fields
                    .iter()
                    .any(|f| f.ty == Type::Int)
                    .then_some(Candidate::Mixed(fields))
            }
        }
    }
}

impl RowJoin<'_> {
    /// Recognize conversion of the private item *after* checking the yield
    /// in its own scope. Its spelling and the target's name don't matter.
    pub(super) fn check(
        &mut self,
        checker: &mut Checker<'_>,
        row: Option<Candidate>,
        target: usize,
        yielded: &mut Expr,
        genexpr: Option<&ast::Expr>,
    ) {
        let ExprKind::Builtin(op @ Builtin::Str, args) = &mut yielded.kind else {
            return;
        };
        let [item] = args.as_slice() else { return };
        if !matches!(item.kind, ExprKind::Local(i) if i == target)
            || item.ty != Type::Int && item.ty != checker.types.string_or_int()
        {
            return;
        }
        if let Some(Candidate::Bytes(bytes)) = row {
            if genexpr.is_some() {
                self.result = Some(decimal_join(
                    self.separator.clone(),
                    bytes,
                    checker.types.optional(Type::Int),
                ));
            }
            return;
        }
        let origins = Arc::new(ir::JoinOrigins {
            join: checker.call_origin(self.call),
            conversion: genexpr.map(|expr| checker.row_conversion_origin(expr)),
        });
        let mut scope = calls::ArgumentScope::default();
        let (op, args) = match row {
            Some(Candidate::Ints(list)) => {
                let args = if genexpr.is_some() {
                    vec![
                        scope.hold(checker, self.separator.clone()),
                        scope.hold(checker, list),
                    ]
                } else {
                    vec![self.separator.clone(), list]
                };
                (Builtin::JoinInts(origins), args)
            }
            Some(Candidate::Mixed(fields)) => {
                let mut args = vec![scope.hold(checker, self.separator.clone())];
                // All list elements finish evaluating before the first pull.
                args.extend(fields.into_iter().map(|field| scope.hold(checker, field)));
                (Builtin::JoinFixedRow(origins), args)
            }
            _ => {
                // Keep the same digit-limit traceback on the ordinary path.
                *op = Builtin::JoinFieldText(origins);
                return;
            }
        };
        let mut result = Expr {
            ty: Type::Str,
            kind: ExprKind::Builtin(op, args),
        };
        if genexpr.is_some() {
            let slot = checker.hidden(Type::Str);
            scope
                .body
                .push(checker.generator_frame(vec![Statement::Assign(slot, result)]));
            scope.clear.push(slot);
            result = checker.local(slot);
        }
        self.result = Some(scope.finish(result));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn inputs(source: &str) -> [String; 2] {
        [
            format!("str(x) for x in {source}"),
            format!("map(str, {source})"),
        ]
    }

    fn body(items: &str, plain_native: bool) -> String {
        let src = format!(
            "def render(s: str, i: int, data: list[int]) -> str:\n    return s.join({items})\n"
        );
        let opts = crate::CompileOptions {
            plain_native,
            ..Default::default()
        };
        let llvm = crate::compile(&src, &opts).unwrap();
        llvm.split_once("@fn_0(")
            .unwrap()
            .1
            .split_once("\n}")
            .unwrap()
            .0
            .to_owned()
    }

    #[test]
    fn integer_lists_use_the_bulk_writer_only_when_specialization_is_enabled() {
        for source in ["data", "[i, 1]"] {
            for items in inputs(source) {
                for plain in [false, true] {
                    let ir = body(&items, plain);
                    assert_eq!(
                        ir.contains("call ptr @imre_str_join_ints("),
                        !plain,
                        "{items}"
                    );
                    assert_eq!(ir.contains("call ptr @imre_str_join("), plain, "{items}");
                }
            }
        }
    }

    #[test]
    fn fixed_row_polls_for_each_field_and_exhaustion() {
        for items in inputs("[s, i]") {
            let ir = body(&items, false);
            assert!(ir.contains("call ptr @imre_str_concat_parts("), "{items}");
            assert_eq!(
                ir.matches("call i1 @imre_typed_interrupt(").count(),
                3,
                "{items}"
            );
            let plain = body(&items, true);
            assert!(plain.contains("call ptr @imre_str_join("), "{items}");
        }
    }

    #[test]
    fn wide_mixed_rows_use_a_list_without_per_field_stack_buffers() {
        let row = format!("[{}s]", "i, ".repeat(ir::STACK_USE_GUIDELINE));
        for items in inputs(&row) {
            let ir = body(&items, false);
            assert!(ir.contains("call ptr @imre_str_join("), "{items}");
            assert!(!ir.contains(" x { ptr, i64 }]"), "{items}");
        }
    }
}
