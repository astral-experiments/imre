//! When source spellings alone cannot identify a Python binding.

use ruff_python_ast as ast;
use ruff_python_ast::visitor::source_order::{SourceOrderVisitor, TraversalSignal};
use ty_python_core::scope::NodeWithScopeKind;

use super::*;

// Use parsed identifiers rather than token text to respect Unicode normalization.
struct Locations<'a, 'db> {
    names: HashMap<&'a str, Vec<TextRange>>,
    annotated: HashSet<Option<FileScopeId>>,
    skipped: &'a [TextRange],
    index: &'db ty_python_core::SemanticIndex<'db>,
}

impl<'a> SourceOrderVisitor<'a> for Locations<'a, '_> {
    fn enter_node(&mut self, node: ast::AnyNodeRef<'a>) -> TraversalSignal {
        let name = match node {
            ast::AnyNodeRef::ExprName(n) => n.id.as_str(),
            ast::AnyNodeRef::Identifier(n) => n.as_str(),
            ast::AnyNodeRef::StmtAnnAssign(s) => {
                self.annotated
                    .insert(self.index.try_expression_scope_id(&*s.target));
                return TraversalSignal::Traverse;
            }
            ast::AnyNodeRef::Keyword(k) => {
                self.visit_expr(&k.value);
                return TraversalSignal::Skip;
            }
            ast::AnyNodeRef::ExprAttribute(a) => {
                self.visit_expr(&a.value);
                return TraversalSignal::Skip;
            }
            _ => return TraversalSignal::Traverse,
        };
        if name.starts_with('_')
            && name.contains("__")
            && !self.skipped.iter().any(|r| r.contains_range(node.range()))
        {
            self.names.entry(name).or_default().push(node.range());
        }
        TraversalSignal::Skip
    }
}

impl Session {
    pub(crate) fn check_name_collisions(
        &self,
        module: usize,
        skipped: &[TextRange],
    ) -> Result<(), (TextRange, String)> {
        let file = self.files[module];
        let parsed = self.parsed(file);
        let index = ty_python_core::semantic_index(&self.db, self.db.program_file(file));
        let locations = std::cell::LazyCell::new(|| {
            let mut names = Locations {
                names: HashMap::new(),
                annotated: HashSet::new(),
                skipped,
                index,
            };
            names.visit_body(parsed.suite());
            names
        });
        for scope in index.scope_ids() {
            let scope = scope.file_scope_id(&self.db);
            let table = index.place_table(scope);
            let region = std::cell::LazyCell::new(|| {
                index
                    .ancestor_scopes(scope)
                    .find_map(|(_, s)| match s.node() {
                        NodeWithScopeKind::Class(c) => {
                            let c = c.node(&parsed);
                            Some(TextRange::new(c.body[0].start(), c.end()))
                        }
                        NodeWithScopeKind::Function(f) => Some(f.node(&parsed).range()),
                        _ => None,
                    })
                    .unwrap_or_else(|| parsed.syntax().range())
            });
            let site = |name: &str| {
                let ranges = locations.names.get(name)?;
                let first = ranges.partition_point(|r| r.start() < region.start());
                ranges.get(first).filter(|&&r| region.contains_range(r))
            };
            for key in table.symbols().map(|s| s.name().as_str()) {
                let runtime_cell = key != "__class__"
                    && stores::implicit_cell(key)
                    && name_lookup::class_closure(index, scope, key).is_some();
                // Python creates annotation state on entry to the namespace,
                // even when the annotated statement itself never executes.
                let annotation_state =
                    matches!(
                        key,
                        "__conditional_annotations__" | "__annotate__" | "__annotations__"
                    ) && name_lookup::lookup(index, scope, table.symbol_id(key).unwrap())
                        != NameLookup::Slot
                        && (locations.annotated.contains(&Some(FileScopeId::global()))
                            || locations.annotated.contains(&None)
                            || index.scope(scope).kind()
                                == ty_python_core::scope::ScopeKind::Class
                                && locations.annotated.contains(&Some(scope)));
                if (runtime_cell || annotation_state)
                    && let Some(at) = site(key)
                {
                    return Err((
                        *at,
                        format!(
                            "'{key}' needs a Python-created binding that has no native representation"
                        ),
                    ));
                }
                let Some(raw) = table.lexical_private_spelling(key) else {
                    continue;
                };
                let Some(at) = site(raw) else {
                    continue;
                };
                if name_lookup::lookup(index, scope, table.symbol_id(key).unwrap())
                    != NameLookup::Slot
                {
                    let message = format!(
                        "class-private name '{raw}' requires lookup as '{key}', which Imre cannot represent"
                    );
                    return Err((*at, message));
                }
                // A closure can spell an outer binding differently. Until
                // native slots use canonical names, refuse mixed spellings.
                if locations.names.contains_key(key) {
                    let message =
                        format!("'{raw}' and '{key}' can be two spellings of the same binding");
                    return Err((*at, message));
                }
            }
        }
        Ok(())
    }
}
