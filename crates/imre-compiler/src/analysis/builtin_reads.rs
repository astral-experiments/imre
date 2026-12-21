//! Prove a bare builtin load from Python's lexical bindings, without inferring its type.

use ruff_python_ast::name::Name;
use ty_python_core::scope::{NodeWithScopeKind, ScopeKind};
use ty_python_core::symbol::ScopedSymbolId;
use ty_python_core::{EnclosingSnapshotResult, PlaceExprRef, SemanticIndex};

use super::*;

#[derive(Clone, Copy, Default, Eq, PartialEq, salsa::SalsaValue)]
struct Uses {
    shadowed: bool,
    nested_write: bool,
    deferred_module_read: bool,
}

enum Lookup {
    Global,
    ClassLocal,
    Slot, // a function local or a closure cell, even when uninitialized
}

fn lookup(index: &SemanticIndex<'_>, scope: FileScopeId, id: ScopedSymbolId) -> Lookup {
    if index.symbol_resolves_to_global_scope(id, scope) {
        Lookup::Global
    } else if index.scope(scope).kind() == ScopeKind::Class
        && index.place_table(scope).symbol(id).is_local()
    {
        // An unbound class local reads from globals instead.
        Lookup::ClassLocal
    } else {
        Lookup::Slot
    }
}

fn deferred(index: &SemanticIndex<'_>, scope: FileScopeId) -> bool {
    // Ty considers all comprehensions eager. At runtime a generator resumes
    // later. Its first iterable already belongs to the enclosing scope.
    index.ancestor_scopes(scope).any(|(_, s)| {
        !s.is_eager() || matches!(s.node(), NodeWithScopeKind::GeneratorExpression(_))
    })
}

pub(crate) fn is_builtin_name(name: &str) -> bool {
    ruff_python_stdlib::builtins::is_python_builtin(name, crate::PYTHON_VERSION.minor, false)
        // The loader supplies these even when the module never assigns them.
        && !matches!(name, "__name__" | "__doc__" | "__spec__" | "__package__" | "__loader__")
}

/// Most files leave builtin spellings untouched. Share this inventory across
/// all uses and inference passes. Salsa invalidates it with the source index.
#[salsa::tracked(returns(ref))]
fn builtin_uses(db: &dyn Db, file: File) -> HashMap<Name, Uses> {
    let index = ty_python_core::semantic_index(db, db.program_file(file));
    let mut result = HashMap::<Name, Uses>::new();
    for scope in index.scope_ids() {
        let scope = scope.file_scope_id(db);
        let table = index.place_table(scope);
        for symbol in table.symbols().filter(|s| is_builtin_name(s.name())) {
            let uses = result.entry(symbol.name().clone()).or_default();
            uses.shadowed |= symbol.is_bound() || symbol.is_declared();
            uses.nested_write |= !scope.is_global() && symbol.is_global() && symbol.is_bound();
            if symbol.is_used() && !uses.deferred_module_read && deferred(index, scope) {
                let id = table.symbol_id(symbol.name()).unwrap();
                uses.deferred_module_read = !matches!(lookup(index, scope, id), Lookup::Slot);
            }
        }
    }
    result
}

impl Session {
    /// A dependency on a later global can be excluded only for a definite
    /// local or capture. An unknown forwarded operand might still read it.
    pub(crate) fn may_read_module_binding(&self, module: usize, expression: &Expr) -> bool {
        let operands = self.operand_types(module);
        let parsed = operands.parsed();
        let Some((Expr::Name(name), scope, file)) =
            operands.original_operand(&parsed, expression.into())
        else {
            return true;
        };
        let index = ty_python_core::semantic_index(&self.db, file);
        index
            .place_table(scope)
            .symbol_id(name.id.as_str())
            .is_none_or(|id| !matches!(lookup(index, scope, id), Lookup::Slot))
    }
    /// Only implicit builtin reads count. An import (even from builtins)
    /// has a reaching definition and must go through ordinary resolution.
    /// The runtime loader rejects wildcard imports before lowering. Named
    /// imports bind regardless of their provider's stubs or inferred type.
    pub(crate) fn reads_builtin(&self, module: usize, expression: &Expr, spelling: &str) -> bool {
        let Some(name) = expression
            .as_name_expr()
            .filter(|n| n.id == spelling && is_builtin_name(spelling))
        else {
            return false;
        };
        // Forwarded or synthesized operands may carry another node's index.
        let operands = self.operand_types(module);
        let parsed = operands.parsed();
        let Some((name_use, scope, file)) = operands.original_operand(&parsed, expression.into())
        else {
            return false;
        };
        let Some(uses) = builtin_uses(&self.db, self.files[module]).get(&name.id) else {
            return false;
        };
        if !uses.shadowed {
            return true;
        }
        if uses.nested_write {
            // A call earlier in this expression could already have installed it.
            return false;
        }
        let index = ty_python_core::semantic_index(&self.db, file);
        let unbound_here = || {
            index
                .try_expression_use_id(name_use.into())
                .is_some_and(|use_id| {
                    index
                        .use_def_map(scope)
                        .bindings_at_use(use_id)
                        .all(|b| b.binding.definition().is_none())
                })
        };
        if scope.is_global() {
            return unbound_here();
        }
        let table = index.place_table(scope);
        let Some(id) = table.symbol_id(name.id.as_str()) else {
            return false;
        };
        match lookup(index, scope, id) {
            Lookup::Slot => return false,
            Lookup::ClassLocal if !unbound_here() => return false,
            _ => {}
        }
        let global = FileScopeId::global();
        if !index
            .place_table(global)
            .symbol_by_name(name.id.as_str())
            .is_some_and(|s| s.is_bound())
        {
            return true;
        }
        if deferred(index, scope) {
            return false;
        }
        // In an eager nested scope, use the module bindings at scope entry.
        match index.enclosing_snapshot(global, PlaceExprRef::Symbol(table.symbol(id)), scope) {
            EnclosingSnapshotResult::FoundBindings(mut b) => {
                b.all(|b| b.binding.definition().is_none())
            }
            // A loop header can reach an eager scope even though its first
            // written binding is later in the loop. Ty sometimes records
            // just the narrowing constraint there, which can't prove absence.
            EnclosingSnapshotResult::FoundConstraint(_)
            | EnclosingSnapshotResult::NoLongerInEagerContext => false,
            EnclosingSnapshotResult::NotFound => true,
        }
    }

    /// Determine if an entry assignment needs storage visible to later calls.
    pub(crate) fn has_deferred_module_read(&self, module: usize, name: &str) -> bool {
        builtin_uses(&self.db, self.files[module])
            .get(name)
            .is_some_and(|u| u.deferred_module_read)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn answers(session: &Session, module: usize) -> Vec<bool> {
        let mut reads = Vec::new();
        ruff_python_ast::helpers::any_over_body(
            session.parsed(session.files[module]).suite(),
            |e| {
                if matches!(e, Expr::Name(n) if n.id == "ord" && n.ctx.is_load()) {
                    reads.push((e.start(), session.reads_builtin(module, e, "ord")));
                }
                false
            },
        );
        reads.sort_unstable();
        reads.into_iter().map(|(_, builtin)| builtin).collect()
    }

    #[test]
    fn lookups_follow_the_scope_and_time_of_execution() {
        let cases: &[(&str, &[bool])] = &[
            ("def f(ord): pass\ndef g(): return ord\n", &[true]),
            (
                "def f(x=ord): return ord\nord = f\nord\n",
                &[true, false, false],
            ),
            ("def f():\n    def g(): return ord\n    ord = g\n", &[false]),
            ("def f():\n    return ord\n    ord: int\n", &[false]),
            ("[ord for ord in ord]\n", &[false, true]),
            ("[ord for x in xs]\nord = other\n", &[true]),
            ("(ord for x in ord)\nord = other\n", &[false, true]),
            (
                "class C:\n    before = ord\n    ord = other\n    after = ord\n    def f(self): return ord\n",
                &[true, false, true],
            ),
            (
                "def write():\n    global ord\n    ord = other\ndef f(): return ord\n",
                &[false],
            ),
            (
                "for x in xs:\n    [ord for y in ys]\n    ord = other\n",
                &[false],
            ),
            ("if flag: ord = other\nord\n", &[false]),
            ("from unknown import ord\nord\n", &[false]),
            ("from builtins import ord\nord\n", &[false]),
        ];
        let root = Path::new("/project");
        let mut session = Session::new(root, &[]).unwrap();
        for (module, (src, expected)) in cases.iter().enumerate() {
            session
                .add(
                    &root.join(format!("m{module}.py")),
                    src,
                    crate::SourceKind::File,
                )
                .unwrap();
            assert_eq!(answers(&session, module), *expected, "{src}");
        }
    }

    #[test]
    fn a_node_index_or_companion_stub_is_not_binding_evidence() {
        let root = Path::new("/project");
        let mut session = Session::new(root, &[]).unwrap();
        session
            .write_file("/project/m.pyi", "def ord(s: str) -> int: ...\n")
            .unwrap();
        let parsed = session
            .add(&root.join("m.py"), "len\nord\n", crate::SourceKind::File)
            .unwrap();
        assert_eq!(answers(&session, 0), [true]);
        let mut name = parsed.suite()[0]
            .as_expr_stmt()
            .unwrap()
            .value
            .as_name_expr()
            .unwrap()
            .clone();
        name.id = "ord".into();
        assert!(!session.reads_builtin(0, &Expr::Name(name), "ord"));
        session.write_file("/project/m.pyi", "").unwrap();
        session
            .write_file("/project/m.py", "from dependency import ord\nord\n")
            .unwrap();
        assert_eq!(answers(&session, 0), [false]);
    }
}
