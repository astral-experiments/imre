//! Checked exception dispatch and protected control transfers.
use super::Emitter;
use crate::ir::{ExceptHandler, ExceptionMatcher, Expr, ExprKind, Statement, Type};
use crate::llvm::{Completion, Value};

impl Emitter<'_, '_> {
    /// Leave the active cleanups before branching to the target's lexical depth.
    pub(super) fn jump_from_regions(&mut self, label: String, depth: usize) {
        self.route(Completion::Jump { label, depth });
    }

    /// Resume the saved action when cleanup falls through. The final destination
    /// is unconditional, including when all predecessors recorded the same action.
    pub(in crate::llvm) fn resume_completions<T>(
        &mut self,
        targets: &[Completion<T>],
        tag: &str,
        mut resume: impl FnMut(&mut Self, &Completion<T>),
    ) {
        let (last, tested) = targets.split_last().expect("reachable finalbody");
        for (index, target) in tested.iter().enumerate() {
            let test = format!("icmp eq {tag}, {index}");
            let selected = self.instruction(test);
            self.when(&selected, |code| resume(code, target));
        }
        resume(self, last);
    }

    pub(super) fn try_statement(
        &mut self,
        body: &[Statement],
        handlers: &[ExceptHandler],
        otherwise: &[Statement],
        finalbody: &[Statement],
    ) {
        let catches_error = !handlers.is_empty() || !finalbody.is_empty();
        if handlers.is_empty()
            && otherwise.is_empty()
            && finalbody.iter().all(|statement| {
                matches!(
                    statement,
                    Statement::Expr(Expr {
                        kind: ExprKind::None,
                        ..
                    })
                )
            })
        {
            return self.block(body);
        }
        self.with_try_cleanups(finalbody, |code, done, depth| {
            code.try_except(body, handlers, otherwise, catches_error, (done, depth));
        });
    }

    /// Emit the protected and else suites, then consume the pending exception
    /// in source order. Handler and else failures use the enclosing error target.
    fn try_except(
        &mut self,
        body: &[Statement],
        handlers: &[ExceptHandler],
        otherwise: &[Statement],
        catches_error: bool,
        (done, depth): (String, usize),
    ) {
        let dispatch = self.label();
        self.protected_suites(body, otherwise, catches_error.then_some(&dispatch));
        if !self.body().terminated {
            self.jump_from_regions(done.clone(), depth);
        }
        if !catches_error {
            return;
        }
        self.start(&dispatch);
        if handlers.is_empty() {
            self.route(Completion::Error);
            return;
        }
        let exception = self.call("imre_error_take", Type::Exception, &[]);
        if self.ordinary_handlers(handlers, &exception, &done, depth) {
            self.void_call("imre_error_set", &[&exception]);
            self.release(&exception);
            self.route(Completion::Error);
        }
    }

    /// Errors in the try suite enter its handler. The else suite runs with the
    /// enclosing target restored, including its fixed-frame cleanup depth.
    fn protected_suites(
        &mut self,
        body: &[Statement],
        otherwise: &[Statement],
        handler: Option<&str>,
    ) {
        let enclosing = handler.map(|handler| {
            let previous = std::mem::replace(&mut self.body.error_target, handler.into());
            let depth = std::mem::replace(&mut self.handler_depth, self.cleanups.len());
            (previous, depth)
        });
        self.emit_block(body);
        if let Some((previous, depth)) = enclosing {
            self.body.error_target = previous;
            self.handler_depth = depth;
        }
        self.emit_block(otherwise);
    }

    /// Enter the handler's binding, emit its checked suite, then unwind a normal
    /// exit through the same lexical cleanup as an explicit loop transfer.
    fn caught_arm(&mut self, handler: &ExceptHandler, caught: &Value, done: &str, depth: usize) {
        self.catch_exception(handler.name, caught);
        self.emit_block(&handler.body);
        if !self.body().terminated {
            self.jump_from_regions(done.to_owned(), depth);
        }
        self.cleanups.pop();
    }

    /// Emit each match and its handler once. A bare handler consumes the exception
    /// unconditionally, so only a chain of conditional handlers can propagate it.
    fn ordinary_handlers(
        &mut self,
        handlers: &[ExceptHandler],
        caught: &Value,
        done: &str,
        depth: usize,
    ) -> bool {
        let exception = &caught.operand;
        let pending = self.temporaries.clone();
        for handler in handlers {
            let condition = match &handler.matcher {
                ExceptionMatcher::Any => {
                    self.caught_arm(handler, caught, done, depth);
                    return false;
                }
                ExceptionMatcher::Categories(kinds) => {
                    let Some((&first, rest)) = kinds.split_first() else {
                        continue;
                    };
                    let mut matched = self.exception_matches(exception, first);
                    for &kind in rest {
                        let next = self.exception_matches(exception, kind);
                        matched = self.instruction(format!("or i1 {matched}, {next}"));
                    }
                    matched
                }
            };
            self.when(&condition, |code| {
                code.caught_arm(handler, caught, done, depth)
            });
            self.temporaries.clone_from(&pending);
        }
        true
    }
}
