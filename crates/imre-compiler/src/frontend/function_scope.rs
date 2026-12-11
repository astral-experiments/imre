//! Free names in expressions, including nested comprehensions and lambda defaults.
use ast::visitor::{self, Visitor};
use ruff_python_ast as ast;
use std::collections::BTreeSet;

pub(super) fn expression_reads(expression: &ast::Expr) -> BTreeSet<String> {
    expression_bindings(expression).0
}

pub(super) fn expression_bindings(expression: &ast::Expr) -> (BTreeSet<String>, BTreeSet<String>) {
    #[derive(Default)]
    struct Names {
        reads: BTreeSet<String>,
        stores: BTreeSet<String>,
    }
    impl<'a> Visitor<'a> for Names {
        fn visit_expr(&mut self, expr: &'a ast::Expr) {
            match expr {
                ast::Expr::Name(n) if n.ctx == ast::ExprContext::Load => {
                    self.reads.insert(n.id.to_string());
                }
                ast::Expr::Named(n) => {
                    if let ast::Expr::Name(target) = &*n.target {
                        self.stores.insert(target.id.to_string());
                    }
                    self.visit_expr(&n.value);
                }
                ast::Expr::Lambda(f) => {
                    imre_ast::visit_lambda_defaults(self, f);
                    let mut child = Self::default();
                    child.visit_expr(&f.body);
                    if let Some(params) = &f.parameters {
                        child
                            .stores
                            .extend(params.iter().map(|arg| arg.name().to_string()));
                    }
                    self.reads
                        .extend(child.reads.difference(&child.stores).cloned());
                }
                expr if let Some(plan) = imre_ast::comprehension::Plan::from_expr(expr) => {
                    self.visit_expr(plan.outer);
                    let mut child = Self::default();
                    let targets: BTreeSet<String> =
                        plan.scope_bindings(|item| child.visit_expr(item));
                    self.stores.append(&mut child.stores);
                    self.reads.extend(child.reads.difference(&targets).cloned());
                }
                _ => visitor::walk_expr(self, expr),
            }
        }
    }
    let mut names = Names::default();
    names.visit_expr(expression);
    (names.reads, names.stores)
}
