//! Resolve bare names from Python's lexical bindings and the order of eager stores.

use ruff_python_ast::name::Name;
use ty_python_core::SemanticIndex;
use ty_python_core::definition::DefinitionKind;
use ty_python_core::scope::{NodeWithScopeKind, ScopeKind};
use ty_python_core::symbol::ScopedSymbolId;

use super::*;

#[derive(Clone, Copy, Default, Eq, PartialEq, salsa::SalsaValue)]
struct Uses {
    implicit: bool,
    shadowed: bool,
    nested_write: bool,
    deferred_module_read: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum NameLookup {
    /// Reads a builtin or the initial value provided by the module loader.
    Implicit,
    /// May read the module binding. Initialization must check that it has run.
    Global,
    /// Searches a possibly bound class local before falling back to globals.
    ClassLocal,
    Slot, // a function local or a closure cell, even when uninitialized
}

/// Find the class that supplies the cell, and the frame that performs the load.
/// Class bodies read their own namespace. Methods, lambdas and generators can
/// close over the defining class, even through intermediate functions.
pub(super) fn class_closure(
    index: &SemanticIndex<'_>,
    scope: FileScopeId,
    name: &str,
) -> Option<(FileScopeId, FileScopeId)> {
    let mut frame = None;
    for (id, ancestor) in index.ancestor_scopes(scope) {
        if id != scope && ancestor.kind() == ScopeKind::Class {
            // A comprehension inlined directly into a class does not capture it.
            return Some((id, frame?));
        }
        if index
            .place_table(id)
            .symbol_by_name(name)
            .is_some_and(|s| s.is_local() || s.is_global())
        {
            return None;
        }
        if !ancestor.is_eager()
            || matches!(
                ancestor.node(),
                NodeWithScopeKind::Class(_) | NodeWithScopeKind::GeneratorExpression(_)
            )
        {
            frame.get_or_insert(id);
        }
    }
    None
}

pub(super) fn lookup(
    index: &SemanticIndex<'_>,
    scope: FileScopeId,
    id: ScopedSymbolId,
) -> NameLookup {
    let name = index.place_table(scope).symbol(id).name();
    if stores::implicit_cell(name) && class_closure(index, scope, name).is_some() {
        NameLookup::Slot
    } else if index.symbol_resolves_to_global_scope(id, scope) {
        NameLookup::Global
    } else if index.scope(scope).kind() == ScopeKind::Class
        && index.place_table(scope).symbol(id).is_local()
    {
        // An unbound class local reads from globals instead.
        NameLookup::ClassLocal
    } else {
        NameLookup::Slot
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

/// Find names with initial values and globals that must survive the entry script's frame.
#[salsa::tracked(returns(ref))]
fn module_uses(db: &dyn Db, file: File) -> HashMap<Name, Uses> {
    let index = ty_python_core::semantic_index(db, db.program_file(file));
    let globals = index.place_table(FileScopeId::global());
    let mut result = HashMap::<Name, Uses>::new();
    for scope in index.scope_ids() {
        let scope = scope.file_scope_id(db);
        let table = index.place_table(scope);
        // A generator local to the script is consumed in its entry frame.
        // Only a separately lowered body needs longer-lived storage.
        let separate_body = index.ancestor_scopes(scope).any(|(_, s)| !s.is_eager());
        for symbol in table.symbols() {
            let implicit = is_builtin_name(symbol.name())
                || matches!(symbol.name().as_str(), "__package__" | "__doc__");
            let module_read = separate_body
                && symbol.is_used()
                && globals
                    .symbol_by_name(symbol.name())
                    .is_some_and(|s| s.is_bound())
                && lookup(index, scope, table.symbol_id(symbol.name()).unwrap())
                    != NameLookup::Slot;
            let nested_write = !scope.is_global() && symbol.is_global() && symbol.is_bound();
            if !implicit && !module_read && !nested_write {
                continue;
            }
            let uses = result.entry(symbol.name().clone()).or_default();
            uses.implicit = implicit;
            uses.shadowed |= symbol.is_bound() || symbol.is_declared();
            uses.nested_write |= nested_write;
            uses.deferred_module_read |= module_read;
        }
    }
    result
}

/// Places where an eager read can precede a store without a control-flow
/// proof. Inside a compound statement the store might be loop-carried,
/// including through a finally suite.
#[derive(PartialEq, Eq, salsa::SalsaValue)]
struct Write {
    statement: TextSize,
    before_store: Option<TextRange>,
    enclosing_if: Option<usize>,
}

fn precedes_stores(
    read: TextRange,
    stores: Option<&[Write]>,
    deferred: bool,
    type_guards: &[usize],
) -> bool {
    stores.is_some_and(|stores| {
        stores.iter().all(|w| {
            w.enclosing_if
                .is_some_and(|n| type_guards.binary_search(&n).is_ok())
                || !deferred
                    && (read.end() <= w.statement
                        || w.before_store.is_some_and(|r| r.contains_range(read)))
        })
    })
}

#[salsa::tracked(returns(ref))]
fn writes(db: &dyn Db, file: File, scope: FileScopeId, name: Name) -> Option<Vec<Write>> {
    let index = ty_python_core::semantic_index(db, db.program_file(file));
    let table = index.place_table(scope);
    let Some(id) = table
        .symbol_id(name.as_str())
        .filter(|id| table.symbol(*id).is_bound())
    else {
        return Some(Vec::new());
    };
    let parsed = ruff_db::parsed::parsed_module(db, db.program_file(file).python_file(db)).load(db);
    let suite = match index.scope(scope).node() {
        NodeWithScopeKind::Module => parsed.suite(),
        NodeWithScopeKind::Class(c) => c.node(&parsed).body.as_slice(),
        _ => return None,
    };
    let mut result = Vec::new();
    for (_, def, _) in index.use_def_map(scope).definitions_with_usage() {
        if def.place(db) != id.into() {
            continue;
        }
        let kind = def.kind(db);
        if matches!(kind, DefinitionKind::AnnotatedAssignment(a) if !a.has_value()) {
            continue;
        }
        let target = kind.target_range(&parsed);
        let n = suite.partition_point(|s| s.end() <= target.start());
        let stmt = suite.get(n).filter(|s| s.range().contains_range(target))?;
        let before_store = match (stmt, kind) {
            (Stmt::Assign(a), DefinitionKind::Assignment(d))
                if std::ptr::eq(&*a.value, d.value(&parsed)) =>
            {
                Some(a.value.range())
            }
            (Stmt::AnnAssign(a), DefinitionKind::AnnotatedAssignment(_))
                if target == a.target.range() =>
            {
                a.value.as_deref().map(Ranged::range)
            }
            (Stmt::FunctionDef(f), DefinitionKind::Function(_)) if target == f.name.range() => {
                Some(stmt.range())
            }
            (Stmt::ClassDef(c), DefinitionKind::Class(_)) if target == c.name.range() => {
                Some(stmt.range())
            }
            _ => None,
        };
        result.push(Write {
            statement: stmt.start(),
            before_store,
            enclosing_if: matches!(stmt, Stmt::If(g) if g.test.end() <= target.start())
                .then_some(n),
        });
    }
    (!result.is_empty()).then_some(result)
}

impl Session {
    /// Keep a name local to the entry frame if any of its writes (such as a
    /// loop target) can't update a shared slot. Immediate callers can still
    /// capture the local. An out-of-frame reader would require a slot.
    pub(crate) fn local_only_stores(
        &self,
        module: usize,
        parsed: &ParsedModuleRef,
        start: usize,
    ) -> HashSet<Name> {
        let tail = &parsed.suite()[start..];
        let mut locals = HashSet::new();
        let mut shared = HashSet::new();
        for write in crate::modules::value_writes(tail) {
            // Deletions don't define a value, so ty doesn't list them below.
            if let Stmt::Delete(delete) = write {
                for target in &delete.targets {
                    ruff_python_ast::helpers::any_over_expr(target, |e| {
                        if let Expr::Name(n) = e
                            && n.ctx.is_del()
                        {
                            locals.insert(n.id.clone());
                        }
                        false
                    });
                }
            } else if let Some(target) = crate::modules::write_target(write) {
                shared.insert(target.range());
            }
        }
        let db = &self.db;
        let index = ty_python_core::semantic_index(db, db.program_file(self.files[module]));
        let scope = FileScopeId::global();
        let globals = index.place_table(scope);
        let start = tail[0].start();
        for (_, def, _) in index.use_def_map(scope).definitions_with_usage() {
            let Some(id) = def.place(db).as_symbol() else {
                continue;
            };
            let kind = def.kind(db);
            if matches!(
                kind,
                DefinitionKind::LoopHeader(_) | DefinitionKind::NestedBindings(_)
            ) {
                continue;
            }
            let target = kind.target_range(parsed);
            if target.start() >= start && !shared.contains(&target) {
                locals.insert(globals.symbol(id).name().clone());
            }
        }
        locals
    }

    /// Zero-argument super also reads the class cell, along with the
    /// first argument of its own frame.
    pub(crate) fn class_cell(&self, module: usize, expression: &Expr) -> Option<TextRange> {
        let operands = self.operand_types(module);
        let parsed = operands.parsed();
        let (read, scope, file) = operands.original_operand(&parsed, expression.into())?;
        let index = ty_python_core::semantic_index(&self.db, file);
        let (class, frame) = class_closure(index, scope, "__class__")?;
        match read.as_name_expr()?.id.as_str() {
            "__class__" => {}
            "super" if index.class_definition_of_method(frame).is_some() => {}
            _ => return None,
        }
        Some(index.scope(class).node().as_class()?.node(&parsed).range())
    }

    pub(crate) fn name_lookup(
        &self,
        module: usize,
        expression: &Expr,
        type_guards: &[usize],
        strip_docstrings: bool,
    ) -> Option<NameLookup> {
        // Forwarded or synthesized operands may carry another node's index.
        let operands = self.operand_types(module);
        let parsed = operands.parsed();
        let (name_use, scope, file) = operands.original_operand(&parsed, expression.into())?;
        let name = name_use.as_name_expr()?;
        // Bytecode creates these bindings in the class namespace even
        // when the source contains no assignment for the symbol table.
        if name.id.starts_with("__")
            && !scope.is_global()
            && let NodeWithScopeKind::Class(class) = ty_python_core::semantic_index(&self.db, file)
                .scope(scope)
                .node()
            && match name.id.as_str() {
                "__module__" | "__qualname__" | "__firstlineno__" => true,
                "__type_params__" => class.node(&parsed).type_params.is_some(),
                "__doc__" => {
                    !strip_docstrings
                        && matches!(
                            class.node(&parsed).body.first(),
                            Some(Stmt::Expr(e)) if e.value.is_string_literal_expr()
                        )
                }
                _ => false,
            }
        {
            return Some(NameLookup::ClassLocal);
        }
        let uses = module_uses(&self.db, self.files[module])
            .get(&name.id)
            .filter(|u| u.implicit);
        if uses.is_some_and(|u| !u.shadowed) {
            return Some(NameLookup::Implicit);
        }
        let index = ty_python_core::semantic_index(&self.db, file);
        let table = index.place_table(scope);
        let id = table.source_symbol_id(name.id.as_str())?;
        let precedes_writes = |owner, deferred: bool, guards: &[usize]| {
            let stores = writes(&self.db, self.files[module], owner, name.id.clone());
            precedes_stores(name_use.range(), stores.as_deref(), deferred, guards)
        };
        Some(match lookup(index, scope, id) {
            NameLookup::Slot => NameLookup::Slot,
            NameLookup::ClassLocal if !precedes_writes(scope, false, &[]) => NameLookup::ClassLocal,
            // With a nested global write, a call in this expression could
            // already have installed the binding.
            _ if uses.is_some_and(|u| !u.nested_write)
                && precedes_writes(FileScopeId::global(), deferred(index, scope), type_guards) =>
            {
                NameLookup::Implicit
            }
            _ => NameLookup::Global,
        })
    }

    /// Determine if an entry assignment needs storage visible to later calls.
    pub(crate) fn needs_module_slot(&self, module: usize, name: &str) -> bool {
        module_uses(&self.db, self.files[module])
            .get(name)
            .is_some_and(|u| u.deferred_module_read || u.nested_write)
    }

    pub(crate) fn has_nested_write(&self, module: usize, name: &str) -> bool {
        module_uses(&self.db, self.files[module])
            .get(name)
            .is_some_and(|u| u.nested_write)
    }

    /// A top-level relative import reads __package__ before it binds any aliases.
    pub(crate) fn import_uses_loader_package(
        &self,
        module: usize,
        import: TextSize,
        type_guards: &[usize],
    ) -> bool {
        let file = self.files[module];
        let name = "__package__";
        module_uses(&self.db, file).get(name).is_none_or(|uses| {
            !uses.nested_write
                && precedes_stores(
                    TextRange::empty(import),
                    writes(&self.db, file, FileScopeId::global(), name.into()).as_deref(),
                    false,
                    type_guards,
                )
        })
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
                    reads.push((
                        e.start(),
                        session.name_lookup(module, e, &[], false) == Some(NameLookup::Implicit),
                    ));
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
    fn slot_requirements_refresh_after_edits() {
        let root = Path::new("/project");
        let mut session = Session::new(root, &[]).unwrap();
        let body = "def copy():\n    global right\n    right = left\n";
        let path = root.join("main.py");
        session
            .add(&path, &format!("{body}left = 1\n"), crate::SourceKind::File)
            .unwrap();
        assert!(session.needs_module_slot(0, "left"));
        assert!(session.needs_module_slot(0, "right"));
        session.write_file(path.to_str().unwrap(), body).unwrap();
        assert!(!session.needs_module_slot(0, "left"));
        assert!(session.needs_module_slot(0, "right"));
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
        assert_eq!(session.name_lookup(0, &Expr::Name(name), &[], false), None);
        session.write_file("/project/m.pyi", "").unwrap();
        session
            .write_file("/project/m.py", "from dependency import ord\nord\n")
            .unwrap();
        assert_eq!(answers(&session, 0), [false]);
    }
}
