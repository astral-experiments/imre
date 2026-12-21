//! Recognize a join of the exact decimal representation of each input integer.

use std::sync::Arc;

use imre_ast::comprehension::Plan;

use super::{Checker, Iteration, LexicalFrame};
use crate::ir::{Builtin, Expr, ExprKind, FixedFrame, FixedOrigin, Type};

enum Numbers {
    Bytes(Expr),
    List(Expr),
    Range(Vec<Expr>),
}

pub(super) struct Consumer {
    pub(super) site: FixedOrigin,
    pub(super) decimal: Option<DecimalJoin>,
}

pub(super) struct DecimalJoin {
    numbers: Numbers,
    conversion: Option<Box<FixedOrigin>>,
}

/// Keep the typed outer input until the target is in scope.
pub(super) struct Candidate<'a> {
    numbers: Numbers,
    target: &'a str,
    consumer: &'a mut Consumer,
}

impl Consumer {
    pub(super) fn generator_frame(&self) -> LexicalFrame {
        LexicalFrame::Positioned(Arc::new(FixedFrame {
            filename: self.site.frame.filename.clone(),
            function: "<genexpr>".into(),
            caller: Some(self.site.clone()),
        }))
    }

    pub(super) fn candidate<'a>(
        &'a mut self,
        plan: &Plan<'a>,
        input: &Iteration,
    ) -> Option<Candidate<'a>> {
        let [clause] = plan.clauses else { return None };
        if !clause.ifs.is_empty() || !plan.output.value().is_call_expr() {
            return None;
        }
        let target = clause.target.as_name_expr()?.id.as_str();
        let numbers = match input {
            Iteration::Range(args) => {
                // A zero step fails while creating the range, before entering
                // the comprehension frame. Keep that check at its own site.
                if let [_, _, step] = args.as_slice()
                    && matches!(step.tagged_integer_literal(), None | Some(0))
                {
                    return None;
                }
                Numbers::Range(args.clone())
            }
            Iteration::Container {
                iterable,
                items: false,
            } => match iterable.ty {
                Type::Bytes | Type::ByteArray => Numbers::Bytes(iterable.clone()),
                Type::ListInt => Numbers::List(iterable.clone()),
                _ => return None,
            },
            _ => return None,
        };
        Some(Candidate {
            numbers,
            target,
            consumer: self,
        })
    }
}

impl Candidate<'_> {
    /// Match the builtin and its private argument after name resolution.
    /// A user function named 'str' might mutate the input between pulls.
    pub(super) fn confirm(self, checker: &Checker<'_>, item: &Expr) {
        if let ExprKind::Builtin(Builtin::Str(origin), args) = &item.kind
            && let [
                Expr {
                    ty: Type::Int,
                    kind: ExprKind::Local(i),
                },
            ] = args.as_slice()
            && checker.names.get(self.target) == Some(i)
        {
            self.consumer.decimal = Some(DecimalJoin {
                numbers: self.numbers,
                conversion: origin.clone(),
            });
        }
    }
}

impl DecimalJoin {
    pub(super) fn join(self, separator: Expr, checker: &Checker<'_>) -> Expr {
        let (op, args) = match self.numbers {
            Numbers::Bytes(bytes) => {
                return decimal_join(separator, bytes, checker.types.optional(Type::Int));
            }
            Numbers::List(list) => (Builtin::JoinIntList(self.conversion), vec![separator, list]),
            Numbers::Range(mut bounds) => {
                if bounds.len() == 1 {
                    bounds.insert(0, Expr::integer(0));
                }
                if bounds.len() == 2 {
                    bounds.push(Expr::integer(1));
                }
                bounds.insert(0, separator);
                (Builtin::JoinIntRange(self.conversion), bounds)
            }
        };
        Expr {
            ty: Type::Str,
            kind: ExprKind::Builtin(op, args),
        }
    }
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

#[cfg(test)]
mod tests {
    use crate::{CompileOptions, compile};

    #[test]
    fn fuse_decimal_conversion_of_the_loop_binding() {
        for (items, expected) in [
            ("str(n) for n in values", Some("ints")),
            ("[str(n) for n in values]", Some("ints")),
            ("str(n) for n in range(start)", Some("int_range")),
            ("[str(n) for n in range(start, -1, -1)]", Some("int_range")),
            ("str(n) for n in range(2, start, step)", None),
            ("str(n) for n in values if n", None),
            ("str(start) for n in values", None),
            ("str(values.pop()) for n in values", None),
            ("str(n) for n in values for m in values", None),
        ] {
            let src = format!(
                "def render(values: list[int], start: int, step: int) -> str:\n    return ','.join({items})\n"
            );
            for plain_native in [false, true] {
                let options = CompileOptions {
                    plain_native,
                    ..Default::default()
                };
                let llvm = compile(&src, &options).unwrap();
                for name in ["ints", "int_range"] {
                    assert_eq!(
                        llvm.contains(&format!("call ptr @imre_str_join_{name}(")),
                        !plain_native && expected == Some(name),
                        "{items}"
                    );
                }
            }
        }
    }
}
