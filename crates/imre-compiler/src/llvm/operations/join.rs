//! Transfer the result of each reachable normal edge into one checked value.
use super::{FunctionBody, Value};

#[derive(Default)]
pub(crate) struct ValueJoin {
    incoming: Vec<(Value, String)>,
}

/// Emit an ordered choice with one continuation for its reachable edges. An
/// unconditional arm ends the chain. A missing else falls through normally.
pub(crate) fn choose<C, T, A>(
    context: &mut C,
    output: fn(&mut C) -> &mut FunctionBody,
    arms: impl IntoIterator<Item = (Option<T>, A)>,
    mut branch: impl FnMut(&mut C, T, &str, &str),
    mut emit: impl FnMut(&mut C, A),
) {
    let done = output(context).name("select_end");
    let mut reachable = false;
    let mut finish = |out: &mut FunctionBody| {
        if !out.terminated {
            out.jump(&done);
            reachable = true;
        }
    };
    for (test, arm) in arms {
        let next = test.map(|test| {
            let out = output(context);
            let yes = out.name("select_yes");
            let no = out.name("select_no");
            branch(context, test, &yes, &no);
            output(context).start(&yes);
            no
        });
        emit(context, arm);
        finish(output(context));
        let Some(next) = next else { break };
        output(context).start(&next);
    }
    let out = output(context);
    finish(out);
    out.start(&done);
    if !reachable {
        out.end("unreachable");
    }
}

impl ValueJoin {
    /// The producer decides the condition and evaluates only the selected arm at
    /// runtime. Each live arm contributes its owned result to the join.
    pub(crate) fn select<C>(
        context: &mut C,
        output: fn(&mut C) -> &mut FunctionBody,
        branch: impl FnOnce(&mut C, &str, &str),
        on_true: impl FnOnce(&mut C) -> Value,
        on_false: impl FnOnce(&mut C) -> Value,
    ) -> Option<Value> {
        let mut join = Self::default();
        choose(
            context,
            output,
            [(Some(branch), Ok(on_true)), (None, Err(on_false))],
            |code, test, yes, no| test(code, yes, no),
            |code, arm| {
                let value = match arm {
                    Ok(yes) => yes(code),
                    Err(no) => no(code),
                };
                join.incoming(output(code), value);
            },
        );
        join.finish(output(context))
    }

    /// Record an arm after its error check and before its normal terminator.
    /// A returning or raising arm contributes no result.
    pub(crate) fn incoming(&mut self, out: &mut FunctionBody, value: Value) {
        if out.terminated {
            return;
        }
        self.incoming.push((value, out.current.clone()));
    }

    pub(crate) fn jump(&mut self, out: &mut FunctionBody, done: &str, value: Value) {
        if !out.terminated {
            self.incoming(out, value);
            out.jump(done);
        }
    }

    fn phi(&self, out: &mut FunctionBody, ty: &str) -> String {
        let first = &self.incoming[0].0.operand;
        if self
            .incoming
            .iter()
            .all(|(value, _)| &value.operand == first)
        {
            return first.to_owned();
        }
        let edges = self
            .incoming
            .iter()
            .map(|(value, block)| format!("[ {}, %{block} ]", value.operand))
            .collect::<Vec<_>>()
            .join(", ");
        out.instruction(format!("phi {ty} {edges}"))
    }

    /// Use the live predecessor list supplied by the control-flow producer.
    pub(crate) fn finish(mut self, out: &mut FunctionBody) -> Option<Value> {
        if self.incoming.len() < 2 {
            return self.incoming.pop().map(|(value, _)| value);
        }
        let ty = self.incoming[0].0.ty;
        debug_assert!(self.incoming.iter().all(|(v, _)| v.ty == ty));
        Some(Value {
            ty,
            small_integer: self.incoming.iter().all(|(v, _)| v.small_integer),
            operand: self.phi(out, ty.llvm()),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_normal_successor_terminates_the_join() {
        let mut out = FunctionBody::new("entry", "failed");
        let exit = |out: &mut FunctionBody| {
            out.end("ret i64 0");
            Value::condition("%dead".into())
        };
        let result = ValueJoin::select(
            &mut out,
            |out| out,
            |out, yes, no| out.branch("%test", yes, no),
            exit,
            exit,
        );
        assert!(result.is_none());
        assert!(out.terminated);
        assert!(out.code.ends_with("  unreachable\n"));
        assert!(!out.code.contains("phi "));
    }

    #[test]
    fn terminated_arms_supply_neither_phi_inputs_nor_owners() {
        let mut join = ValueJoin::default();
        let mut out = FunctionBody::new("left", "failed");
        out.end("ret i64 0");
        join.jump(&mut out, "end", Value::condition("%dead".into()));
        assert!(join.finish(&mut out).is_none());

        let mut join = ValueJoin::default();
        out.start("only");
        join.jump(&mut out, "end", Value::condition("%live".into()));
        out.start("end");
        let Some(Value { operand: id, .. }) = join.finish(&mut out) else {
            panic!("sole reachable result")
        };
        assert_eq!(id, "%live");
        assert!(!out.code.contains("%dead"));
        assert!(!out.code.contains("phi "));
    }
}
