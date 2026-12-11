#[test]
fn check_and_compile_reject_the_same_replace_operand() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("main.py");
    std::fs::write(
        &path,
        "try:\n    print(\"x\".replace(\"x\", (1 == \"q\",)))\nexcept TypeError:\n    pass\n",
    )
    .unwrap();

    let error = imre_compiler::check_file(&path, None).unwrap_err();
    assert!(error.contains("replace"), "{error}");
    assert!(error.contains("main.py:2:11"), "{error}");
    assert_eq!(
        imre_compiler::compile_file(&path, None, &Default::default())
            .err()
            .unwrap(),
        error
    );
}
