use imre_compiler::{CompileOptions, check_file, compile_file};

#[test]
fn inferred_containers_require_consistent_elements_through_aliases() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("main.py");
    for body in [
        "a = [1]; b = a; b.append(VALUE)",
        "a = {'one': 1}; b = a; b['two'] = VALUE",
        "a = {1}; b = a; b.add(VALUE)",
    ] {
        std::fs::write(&file, body.replace("VALUE", "2")).unwrap();
        check_file(&file, None).unwrap();
        compile_file(&file, None, &CompileOptions::default()).unwrap();
        std::fs::write(&file, body.replace("VALUE", "'two'")).unwrap();
        let error = check_file(&file, None).expect_err(body);
        assert!(error.contains("main.py:1:"), "{error}");
        assert_eq!(
            compile_file(&file, None, &CompileOptions::default())
                .err()
                .unwrap(),
            error
        );
    }
}

#[test]
fn mutable_contracts_survive_aliases_and_writes() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("main.py");
    for imports in ["", "import math\n"] {
        for body in [
            "values: list[int] = [1, 2]; values[:] = [True]",
            "a: list[int] = []; b = a; b.append('wrong')",
            "def change(xs): xs.append(True)\na: list[int] = []\nchange(a)",
            "a: list[int] = [1]; b = a; b.extend(['wrong'])",
            "x: list[int] = [1]; x += [True]; print(x)",
            "x: list[int] = [1]; alias = x; alias += [True]; print(x)",
            "x: list[int] = [1]; alias = x\nfor _ in range(2): alias += [True]",
            "x: list[int] = [1]; x += (True for _ in range(2))",
            "x: list[int] = [1]; rhs = [1, True]; x += rhs",
            "x = [1]; alias: list[int] = x; x += (True,)",
            "x: list[int] = [1]; alias = x; alias.extend([2]); alias.append(True)",
            "def take(x: list[int]) -> None: pass\nx: list[int] = [1]; alias = x; alias += ['s']; take(x)",
            "def take(x: list[int]) -> None: pass\ng = take; a = [1]; a.append('other'); g([True])",
            "a = [1]; b: list[int] = a; a.append('wrong')",
            "d: dict[str, int] = {}; other = d; other['a'] = False",
            "s: set[int] = {1}; other = s; other.add('wrong')",
            "def take(x: list[int]) -> None: pass\na = [1]; b = a; b.append('text'); take(a)",
            "def take(x: list[int]) -> None: pass\ng = take; a = [1]; b = a; b[0] = False; g(a)",
            "def take(x: dict[str, int]) -> None: pass\na = {}; b = a; b['k'] = 'bad'; take(a)",
            "def take(x: int) -> str: return 'ok'\na = [1]; a.append(take('wrong'))",
        ] {
            std::fs::write(&file, format!("{imports}{body}\n")).unwrap();
            let e = check_file(&file, None).expect_err(body);
            assert!(
                e.contains("expected")
                    || e.contains("invalid-argument-type")
                    || e.contains("invalid-assignment"),
                "{body}: {e}"
            );
        }
    }
}

#[test]
fn an_aliased_augmented_assignment_suggests_a_native_operation() {
    let source = "values: list[int] = [1]\nalias = values\nalias += [2]\nprint(values)\n";
    let error = imre_compiler::check(source).unwrap_err();
    assert!(
        error.contains(":3:1:") && error.contains("list.extend"),
        "{error}"
    );
    imre_compiler::check(&source.replace("alias += [2]", "alias.extend([2])")).unwrap();
}

#[test]
fn excluded_body_cannot_constrain_an_allocation() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("main.py");
    std::fs::write(&file, "a = []\ndef unused() -> None: a.append('s')\ndef take(x: list[int]) -> None: pass\na.append(1); take(a)\n").unwrap();
    imre_compiler::check_file_with_options(
        &file,
        None,
        &CompileOptions {
            reachable_only: true,
            ..Default::default()
        },
    )
    .unwrap();
}
