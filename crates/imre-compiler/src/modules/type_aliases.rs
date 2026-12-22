//! Import-time type expressions have no observable runtime object in this
//! subset: their names may annotate values, or call a sealed NewType constructor.

use super::*;

pub(super) fn type_statement(stmt: &ast::Stmt) -> bool {
    matches!(stmt, ast::Stmt::Import(_) | ast::Stmt::ImportFrom(_))
        || matches!(stmt, ast::Stmt::Assign(assign) if matches!(assign.targets.as_slice(), [ast::Expr::Name(_)]))
}

/// Refuse dynamic subscriptions and unbound names: module-level aliases
/// really evaluate in Python and may raise before the next statement.
pub(super) fn static_type(modules: &[SourceModule], module: ModuleId, value: &ast::Expr) -> bool {
    match value {
        ast::Expr::Name(n) if !modules[module].bindings.contains_key(n.id.as_str()) => {
            matches!(
                n.id.as_str(),
                "str"
                    | "object"
                    | "bytes"
                    | "bool"
                    | "int"
                    | "float"
                    | "list"
                    | "dict"
                    | "set"
                    | "tuple"
                    | "type"
            )
        }
        ast::Expr::Name(_) | ast::Expr::Attribute(_) => matches!(
            resolve_binding(modules, module, value),
            Some(
                Binding::TypeAlias(..)
                    | Binding::Intrinsic(
                        Intrinsic::BinaryIO
                            | Intrinsic::TextIO
                            | Intrinsic::Iterable
                            | Intrinsic::Iterator
                            | Intrinsic::TYPING_SEQUENCE
                            | Intrinsic::NominalClass("collections.abc.Sequence")
                            | Intrinsic::Mapping
                            | Intrinsic::TYPING_MAPPING
                            | Intrinsic::Declaration("collections.abc.Collection")
                            | Intrinsic::Literal
                    )
            )
        ),
        ast::Expr::Tuple(t) => t.elts.iter().all(|v| static_type(modules, module, v)),
        ast::Expr::NoneLiteral(_) | ast::Expr::EllipsisLiteral(_) | ast::Expr::StringLiteral(_) => {
            true
        }
        ast::Expr::Subscript(s) => {
            let builtin = s.value.as_name_expr().is_some_and(|n| {
                matches!(n.id.as_str(), "tuple" | "list" | "set" | "dict" | "type")
                    && !modules[module].bindings.contains_key(n.id.as_str())
            });
            let binding = resolve_binding(modules, module, &s.value);
            let argument = |arg: &ast::Expr| match arg {
                ast::Expr::Tuple(_) | ast::Expr::EllipsisLiteral(_) => false,
                ast::Expr::StringLiteral(text) => {
                    ruff_python_stdlib::identifiers::is_identifier(text.value.to_str())
                }
                _ => match resolve_binding(modules, module, arg) {
                    Some(Binding::Definition(id)) => matches!(
                        &modules[id.module].parsed.syntax().body[id.statement],
                        ast::Stmt::ClassDef(c) if c.arguments.is_none() && c.decorator_list.is_empty()
                    ),
                    _ => static_type(modules, module, arg),
                },
            };
            if binding == Some(Binding::Intrinsic(Intrinsic::Named("typing.Tuple"))) {
                return match &*s.slice {
                    ast::Expr::Tuple(items) => match items.elts.as_slice() {
                        [item, ast::Expr::EllipsisLiteral(_)] => argument(item),
                        items => items.iter().all(argument),
                    },
                    item => argument(item),
                };
            }
            if binding == Some(Binding::Intrinsic(Intrinsic::Callable)) {
                return matches!(&*s.slice, ast::Expr::Tuple(items)
                    if matches!(items.elts.as_slice(), [ast::Expr::List(params), result]
                        if params.elts.iter().all(argument) && argument(result)));
            }
            if binding == Some(Binding::Intrinsic(Intrinsic::Union)) {
                // Union hashes its parameters. A class with a custom metaclass
                // could run user code here, even when the alias is never read.
                let ast::Expr::Tuple(items) = &*s.slice else {
                    return false;
                };
                return items.elts.len() > 1
                    && items.elts.iter().all(|value| {
                        match resolve_binding(modules, module, value) {
                            Some(Binding::Intrinsic(Intrinsic::Path)) => true,
                            None | Some(Binding::Definition(_)) => {
                                value.is_none_literal_expr()
                                    || (value.is_name_expr() || value.is_subscript_expr())
                                        && argument(value)
                            }
                            _ => false,
                        }
                    });
            }
            if builtin || binding == Some(Binding::Intrinsic(Intrinsic::Literal)) {
                return static_type(modules, module, &s.slice);
            }
            // typing generics check arity and parse forward references at
            // subscription time, even if nobody later uses the alias.
            let arity = match binding {
                Some(Binding::Intrinsic(Intrinsic::Mapping | Intrinsic::TYPING_MAPPING)) => 2,
                Some(Binding::Intrinsic(
                    Intrinsic::Named("typing.List")
                    | Intrinsic::Iterable
                    | Intrinsic::Iterator
                    | Intrinsic::TYPING_SEQUENCE
                    | Intrinsic::NominalClass("collections.abc.Sequence")
                    | Intrinsic::Declaration("collections.abc.Collection"),
                )) => 1,
                _ => return false,
            };
            let arguments = match &*s.slice {
                ast::Expr::Tuple(t) => t.elts.as_slice(),
                arg => std::slice::from_ref(arg),
            };
            arguments.len() == arity && arguments.iter().all(argument)
        }
        _ => false,
    }
}

impl Loader<'_> {
    pub(super) fn add_alias(&mut self, module: ModuleId, alias: TypeAlias) -> Binding {
        let aliases = &mut self.modules[module].aliases;
        let index = aliases.len();
        aliases.push(alias);
        Binding::TypeAlias(module, index)
    }

    pub(super) fn alias_declaration(
        &mut self,
        module: ModuleId,
        stmt: &ast::Stmt,
    ) -> Result<bool, String> {
        let ast::Stmt::Assign(assign) = stmt else {
            return Ok(false);
        };
        let [ast::Expr::Name(name)] = assign.targets.as_slice() else {
            return Ok(false);
        };
        // A fixed class has one definition. Public aliases such as
        // selectors.DefaultSelector must construct that very same class.
        if matches!(&*assign.value, ast::Expr::Name(_))
            && let Some(binding @ Binding::Definition(def)) =
                resolve_binding(&self.modules, module, &assign.value)
            && matches!(
                &self.modules[def.module].parsed.syntax().body[def.statement],
                ast::Stmt::ClassDef(_)
            )
        {
            self.bind(module, name.id.as_str(), binding, name)?;
            return Ok(true);
        }
        let alias = match &*assign.value {
            ast::Expr::Call(call)
                if resolve_binding(&self.modules, module, &call.func)
                    == Some(Binding::Intrinsic(Intrinsic::NewType)) =>
            {
                let [ast::Expr::StringLiteral(label), value] = call.arguments.args.as_ref() else {
                    return Ok(false);
                };
                if !call.arguments.keywords.is_empty()
                    || label.value.to_str() != name.id.as_str()
                    || !matches!(value, ast::Expr::Name(_))
                    || !static_type(&self.modules, module, value)
                {
                    return Ok(false);
                }
                TypeAlias::NewType(value.clone())
            }
            value @ ast::Expr::Subscript(_) if static_type(&self.modules, module, value) => {
                TypeAlias::Expression(value.clone())
            }
            _ => return Ok(false),
        };
        let binding = self.add_alias(module, alias);
        self.bind(module, name.id.as_str(), binding, name)?;
        Ok(true)
    }
}
