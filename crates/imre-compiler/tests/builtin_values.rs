#[test]
fn iter_on_a_checked_deque_uses_its_native_cursor() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("main.py");
    std::fs::write(
        &path,
        "\
from collections import deque

def take(q: deque[int]) -> int:
    cursor = iter(q)
    return next(iter(cursor))

print(take(deque([41])))
",
    )
    .unwrap();
    let program = imre_compiler::compile_file(&path, None, &Default::default()).unwrap();
    assert_eq!(
        program
            .llvm_ir
            .matches("call ptr @imre_deque_iter(")
            .count(),
        1
    );
}

#[test]
fn math_perm_with_computed_none_keeps_imported_calls_checked() {
    let root = tempfile::tempdir().unwrap();
    let scores = root.path().join("scores.py");
    let entry = root.path().join("main.py");
    std::fs::write(&scores, "def take(value: int) -> int:\n    return value\n").unwrap();
    let source = "\
import math
from scores import take

def default_k():
    return None

def unused():
    return math.perm(6, default_k())
";
    std::fs::write(&entry, format!("{source}\nprint(take(7))\n")).unwrap();
    imre_compiler::compile_file(&entry, Some(root.path()), &Default::default()).unwrap();

    std::fs::write(&entry, format!("{source}\nprint(take('x'))\n")).unwrap();
    let error = imre_compiler::check_file(&entry, Some(root.path())).unwrap_err();
    assert!(error.contains("int") && error.contains("str"), "{error}");
}

#[test]
fn isinstance_narrows_an_imported_log_record() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("main.py");
    std::fs::write(
        &path,
        r#"from logging import LogRecord as Entry

def message(value: Entry | bool | None) -> str:
    if isinstance(value, Entry):
        return value.getMessage()
    return "veto"

print(message(Entry("root", 20, "log.py", 1, "ok", (), None)), message(False), message(None))
"#,
    )
    .unwrap();
    imre_compiler::check_file(&path, None).unwrap();
}

#[test]
fn builtin_errors_point_to_the_failing_operand() {
    for (source, expected) in [
        (
            "import re\nprint(re.compile('[').findall('abc'))",
            "2:18: Imre: unclosed regex character class",
        ),
        (
            "import re\nre.compile(r'[(?=](?=ok)').findall('=ok')",
            "2:19: Imre: unsupported regex lookahead `(?=...)`",
        ),
        (
            "import bisect\nbisect.bisect_left([1, 2], 2, key=abs)",
            "2:35: Imre: bisect.bisect_left only supports key=None",
        ),
        (
            "import base64\nbase64.b32decode(casefold=3, s=b'MY======')",
            "2:27: Imre: expected bool, got int",
        ),
        (
            "from itertools import accumulate\nprint(list(accumulate([1, 2], 3)))",
            "2:31: Imre: expected None or (int, int) -> int, got int",
        ),
    ] {
        let error = imre_compiler::check(source).unwrap_err();
        assert!(error.ends_with(expected), "{error}");
    }
}
