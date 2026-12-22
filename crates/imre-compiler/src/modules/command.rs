//! Resolve a literal sys.path prefix before loading a command's imports.

use super::{Binding, Intrinsic, IntrinsicModule, Loader, ModuleId, PathBuf, Session, ast};

#[derive(Default)]
pub(super) struct CommandPath {
    pub(super) assignment: Option<usize>,
    pub(super) paths: Vec<PathBuf>,
}

impl Loader<'_> {
    // Root zero always identifies the application, even if an explicit prefix
    // takes precedence or a safe invocation omits it from the search.
    pub(super) fn search_order(&self, last: usize) -> impl Iterator<Item = usize> + use<> {
        let prefix = self.command_path.paths.len();
        (1..=prefix)
            .chain((!self.skip_current_root).then_some(0))
            .chain(prefix + 1..=last)
    }

    pub(super) fn prepare_command_path(&mut self, entry: ModuleId) -> Result<(), String> {
        // A preceding read, import, or rebinding could observe the old path.
        let parsed = self.modules[entry].parsed.clone();
        let suite = parsed.suite();
        let start = usize::from(crate::frontend::docstring_literal(suite).is_some());
        let [ast::Stmt::Import(import), ast::Stmt::Assign(assign), ..] = &suite[start..] else {
            return Ok(());
        };
        let [alias] = import.names.as_slice() else {
            return Ok(());
        };
        if import.is_lazy || alias.name.as_str() != "sys" {
            return Ok(());
        }
        let name = alias.asname.as_ref().unwrap_or(&alias.name).as_str();
        let is_path = |expr: &ast::Expr| {
            matches!(expr, ast::Expr::Attribute(attr) if attr.attr.as_str() == "path"
                && matches!(&*attr.value, ast::Expr::Name(base) if base.id.as_str() == name))
        };
        if !matches!(assign.targets.as_slice(), [target] if is_path(target)) {
            return Ok(());
        }
        let module = &self.modules[entry];
        let invalid = || {
            module.error(
                assign,
                "prepend a literal list of absolute directories with sys.path = [...] + sys.path",
            )
        };
        let ast::Expr::BinOp(add) = &*assign.value else {
            return Err(invalid());
        };
        let ast::Expr::List(list) = &*add.left else {
            return Err(invalid());
        };
        if add.op != ast::Operator::Add || !is_path(&add.right) {
            return Err(invalid());
        }
        let mut roots = Vec::new();
        let mut paths = Vec::new();
        for element in &list.elts {
            let path = literal_path(element, name)
                .filter(|p| p.is_absolute())
                .ok_or_else(invalid)?;
            let directory = self.fs.canonicalize(&path).map_err(|err| {
                module.error(
                    element,
                    &format!("sys.path entry {}: {err}", path.display()),
                )
            })?;
            if !self.fs.is_dir(&directory) {
                return Err(module.error(element, "sys.path entries must be directories"));
            }
            self.inputs
                .directories
                .push((path.clone(), directory.clone()));
            roots.push(directory);
            paths.push(path);
        }
        if list.elts.iter().any(ast::Expr::is_call_expr) {
            self.reject_stdlib_shadow("os")?;
        }
        self.command_path = CommandPath {
            assignment: Some(start + 1),
            paths,
        };
        if !roots.is_empty() {
            self.archive_roots += roots.len();
            self.search_roots.splice(..0, roots);
            // No dependencies have been resolved yet. Check the original source
            // against the extended roots, retaining its offsets and diagnostics.
            self.session = Session::new(&self.root, &self.search_roots)?;
            let module = &mut self.modules[entry];
            module.parsed =
                self.session
                    .add(&module.path, &module.source, crate::SourceKind::Command)?;
        }
        Ok(())
    }
}

/// Accept strings and literal paths decoded through the sealed os.fsdecode.
fn literal_path(expr: &ast::Expr, sys_name: &str) -> Option<PathBuf> {
    if let ast::Expr::StringLiteral(path) = expr {
        return Some(path.value.to_str().into());
    }
    let call = expr.as_call_expr()?;
    let method = call.func.as_attribute_expr()?;
    let import = method.value.as_call_expr()?;
    if sys_name == "__import__"
        || import.func.as_name_expr()?.id.as_str() != "__import__"
        || !import.arguments.keywords.is_empty()
        || !call.arguments.keywords.is_empty()
    {
        return None;
    }
    let [ast::Expr::StringLiteral(module)] = import.arguments.args.as_ref() else {
        return None;
    };
    let [ast::Expr::BytesLiteral(bytes)] = call.arguments.args.as_ref() else {
        return None;
    };
    let provider = IntrinsicModule::named(module.value.to_str())?;
    if provider.symbol(method.attr.as_str()) != Some(Binding::Intrinsic(Intrinsic::FsDecode)) {
        return None;
    }
    String::from_utf8(bytes.value.bytes().collect())
        .ok()
        .map(PathBuf::from)
}
