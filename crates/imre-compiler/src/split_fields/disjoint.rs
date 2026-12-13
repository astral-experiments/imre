//! Test set membership on borrowed split fields. Keep source evaluation at
//! the split and read the set at the test, including intervening mutations.
use super::*;
use crate::ir::{Function, TextOperation, rewrite_statements};

/// A replacement into the delimiter simply introduces another delimiter.
/// If the delimiter is whitespace, strip trims those delimiters too.
fn scan(split: &Expr) -> Option<(Builtin, &Expr)> {
    let (mut source, byte) = split.byte_split()?;
    let mut separators = 1u128 << byte;
    let mut strip = false;
    if imre_ast::strings::python_whitespace(char::from(byte))
        && let ExprKind::Builtin(Builtin::Text(TextOperation::Strip(0)), args) = &source.kind
        && let [input] = args.as_slice()
    {
        strip = true;
        source = input;
    }
    while let ExprKind::Builtin(Builtin::StringReplace, args) = &source.kind
        && let [input, old, new] = args.as_slice()
        && let (ExprKind::Str(old), ExprKind::Str(new)) = (&old.kind, &new.kind)
        && let [from] = *old.as_bytes()
        && new.as_bytes() == [byte]
    {
        separators |= 1u128 << from;
        source = input;
    }
    let mask = [separators as u64, (separators >> 64) as u64];
    Some((Builtin::SetSplitDisjoint { mask, strip }, source))
}

pub(super) fn specialize(f: &mut Function, reads: &[usize], writes: &[usize]) {
    let mut candidates = std::collections::HashMap::new();
    walk_expressions(&f.body, &mut |e| {
        if let ExprKind::Builtin(Builtin::SetStrDisjoint, args) = &e.kind
            && let ExprKind::Local(slot) = args[1].kind
            && reads[slot] == 1
            && writes[slot] == 1
        {
            candidates.insert(slot, None);
        }
    });
    rewrite_statements(&mut f.body, &mut |s| {
        if let Statement::Assign(slot, value) = s
            && let Some(test) = candidates.get_mut(slot)
            && let Some((op, source)) = scan(value)
        {
            *test = Some(op);
            *value = source.clone();
            f.locals[*slot] = Type::Str;
        }
    });
    walk_expressions_mut(&mut f.body, &mut |e| {
        if let ExprKind::Builtin(op @ Builtin::SetStrDisjoint, args) = &mut e.kind
            && let ExprKind::Local(slot) = args[1].kind
            && let Some(Some(test)) = candidates.remove(&slot)
        {
            *op = test;
            args[1].ty = Type::Str;
        }
    });
}

#[cfg(test)]
mod tests {
    #[test]
    fn only_unobserved_lists_become_delimiter_scans() {
        let source = r#"def probe(s: str, keys: set[str]) -> bool:
    fields = s.replace("|", " ").strip().split(" ")
    return len(keys.intersection(fields)) == 0
print(probe("a|b", {"a"}))"#;
        let compile =
            |source: &str| crate::compile(source, &crate::CompileOptions::default()).unwrap();
        let llvm = compile(source);
        assert!(llvm.contains("call i32 @imre_set_split_disjoint"));
        assert!(!llvm.contains("call ptr @imre_str_replace"));
        assert!(!llvm.contains("call ptr @imre_str_split("));
        for effect in [
            "saved = fields\n    print(len(saved))",
            "fields.clear()",
            "print(len(fields))",
        ] {
            let changed = source.replace("    return", &format!("    {effect}\n    return"));
            let llvm = compile(&changed);
            assert!(llvm.contains("call i32 @imre_set_str_disjoint"), "{effect}");
            assert!(
                !llvm.contains("call i32 @imre_set_split_disjoint"),
                "{effect}"
            );
        }
        let counted = compile(&source.replace("replace(\"|\", \" \")", "replace(\"|\", \" \", 1)"));
        assert!(counted.contains("call ptr @imre_str_replace_count"));
    }
}
