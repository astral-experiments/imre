//! Parse Python's command-string boundary before handing the body to the native compiler.

use std::env;
use std::ffi::OsString;
use std::path::PathBuf;

use imre_compiler::{CommandFlags, PythonCommand};

pub(super) enum Invocation {
    Command(PythonCommand),
    Script {
        path: PathBuf,
        flags: CommandFlags,
        executable: String,
    },
}

enum Input {
    Command(String),
    Script(PathBuf),
}

/// The command or script ends interpreter option parsing; remaining words belong to the program.
pub(super) fn parse(
    first: OsString,
    args: &mut impl Iterator<Item = OsString>,
) -> Result<Invocation, String> {
    let mut args = std::iter::once(first).chain(args);
    let mut isolated = false;
    let mut safe_path = false;
    let mut no_site = false;
    let mut no_user_site = false;
    let mut ignore_environment = false;
    let mut context_option = None;
    let mut frozen_option = None;
    let mut warn_default_encoding = false;
    let mut optimize: i32 = 0;
    let mut dont_write_bytecode = false;
    let mut unbuffered = false;
    let mut utf8 = None;
    let mut warnoptions = Vec::new();
    let input = 'options: loop {
        let arg = args.next().ok_or("expected a script or -c CODE")?;
        if arg == "--include-module" {
            return Err(super::cli::DYNAMIC_IMPORT.into());
        }
        if arg == "-" {
            return Err("Imre cannot compile standard input. Pass a script or -c CODE.".into());
        }
        if arg == "--" {
            break Input::Script(args.next().ok_or("expected a script after --")?.into());
        }
        if arg.as_encoded_bytes().starts_with(b"--") {
            return Err(format!(
                "unknown interpreter option: {}. See imre --help.",
                arg.display()
            ));
        }
        if !arg.as_encoded_bytes().starts_with(b"-") {
            break Input::Script(arg.into());
        }
        let mut flags = arg
            .to_str()
            .and_then(|arg| arg.strip_prefix('-'))
            .ok_or("expected -c and a command string")?
            .chars();
        while let Some(flag) = flags.next() {
            match flag {
                'I' => {
                    isolated = true;
                    ignore_environment = true;
                }
                'E' => ignore_environment = true,
                'P' => safe_path = true,
                'S' => no_site = true,
                's' => no_user_site = true,
                'O' => optimize = optimize.checked_add(1).ok_or("too many -O options")?,
                'B' => dont_write_bytecode = true,
                'u' => unbuffered = true,
                'c' => break 'options Input::Command(operand(flags.as_str(), &mut args, "-c")?),
                'm' => return Err(super::cli::MODULE_LAUNCH.into()),
                'W' => {
                    warnoptions.push(operand(flags.as_str(), &mut args, "-W")?);
                    break;
                }
                'X' => {
                    let option = operand(flags.as_str(), &mut args, "-X")?;
                    match option.split_once('=').unwrap_or((&option, "")) {
                        ("frozen_modules", value) => {
                            frozen_option = Some(frozen_modules(value)?);
                        }
                        ("context_aware_warnings", value) => {
                            let enabled = match value {
                                "0" => false,
                                "1" => true,
                                _ => return Err("-X context_aware_warnings expects 0 or 1".into()),
                            };
                            context_option.get_or_insert(enabled);
                        }
                        ("warn_default_encoding", _) => warn_default_encoding = true,
                        ("utf8", _) => {
                            let value = match option.as_str() {
                                "utf8" | "utf8=1" => true,
                                "utf8=0" => false,
                                _ => {
                                    return Err(format!(
                                        "unsupported -X option: {option}. See imre --help."
                                    ));
                                }
                            };
                            // CPython's preconfiguration uses the first matching -X option.
                            utf8.get_or_insert(value);
                        }
                        _ => {
                            return Err(format!(
                                "unsupported -X option: {option}. See imre --help."
                            ));
                        }
                    }
                    break;
                }
                _ => return Err(format!("unknown interpreter option: -{flag}")),
            }
        }
    };
    let utf8_mode = match utf8 {
        Some(value) => Some(value),
        None => match (!ignore_environment)
            .then(|| env::var_os("PYTHONUTF8"))
            .flatten()
        {
            Some(value) if value == "1" => Some(true),
            Some(value) if value == "0" => Some(false),
            Some(value) if !value.is_empty() => return Err("PYTHONUTF8 must be 0 or 1".into()),
            _ => None,
        },
    };
    let env_flag = |key| {
        if ignore_environment {
            return 0;
        }
        env::var_os(key)
            .filter(|v| !v.is_empty())
            .map_or(0, |value| {
                // CPython treats a nonempty value that is not a nonnegative C int as 1.
                value
                    .to_str()
                    .and_then(|s| {
                        s.trim_start_matches([' ', '\t', '\n', '\x0b', '\x0c', '\r'])
                            .parse::<i32>()
                            .ok()
                    })
                    .filter(|&v| v >= 0)
                    .unwrap_or(1)
            })
    };
    if !ignore_environment
        && env::var_os("PYTHONTRACEMALLOC").is_some_and(|s| !s.is_empty() && s != "0")
    {
        return Err(
            "native-only Imre cannot trace Python allocations. Unset PYTHONTRACEMALLOC or use -E."
                .into(),
        );
    }
    let mut context_aware_warnings = false;
    if !ignore_environment && let Some(value) = env::var_os("PYTHON_CONTEXT_AWARE_WARNINGS") {
        context_aware_warnings = imre_ast::startup::parse_context_flag(&value)
            .ok_or("PYTHON_CONTEXT_AWARE_WARNINGS must be 0 or 1")?;
    }
    let mut frozen = true;
    if !ignore_environment && let Some(value) = env::var_os("PYTHON_FROZEN_MODULES") {
        frozen = frozen_modules(
            value
                .to_str()
                .ok_or("PYTHON_FROZEN_MODULES must be UTF-8")?,
        )?;
    }
    let env_present =
        |key| !ignore_environment && env::var_os(key).is_some_and(|value| !value.is_empty());
    if env_present("PYTHONFAULTHANDLER") {
        return Err(
            "native-only Imre has no Python fault handler. Unset PYTHONFAULTHANDLER or use -E."
                .into(),
        );
    }
    let flags = CommandFlags {
        isolated,
        ignore_environment,
        context_aware_warnings: context_option.unwrap_or(context_aware_warnings),
        frozen_modules: frozen_option.unwrap_or(frozen),
        optimize: optimize.max(env_flag("PYTHONOPTIMIZE")),
        safe_path: safe_path || isolated || env_present("PYTHONSAFEPATH"),
        no_user_site: no_user_site || isolated || env_flag("PYTHONNOUSERSITE") != 0,
        no_site,
        dont_write_bytecode: dont_write_bytecode || env_flag("PYTHONDONTWRITEBYTECODE") != 0,
        unbuffered: unbuffered || env_flag("PYTHONUNBUFFERED") != 0,
        utf8_mode,
        warn_default_encoding: warn_default_encoding || env_present("PYTHONWARNDEFAULTENCODING"),
        has_warning_options: !warnoptions.is_empty() || env_present("PYTHONWARNINGS"),
        warnoptions,
    };
    let executable = env::current_exe().map_err(|e| e.to_string())?;
    let executable = venv_launcher(&executable)
        .unwrap_or(executable)
        .into_os_string()
        .into_string()
        .map_err(|_| "interpreter path is not UTF-8")?;
    let invocation = match input {
        Input::Command(source) => Invocation::Command(PythonCommand {
            source: dedent(source),
            flags,
            executable,
        }),
        Input::Script(path) => Invocation::Script {
            path,
            flags,
            executable,
        },
    };
    Ok(invocation)
}

/// Retain the invocation path when a virtual environment symlinks the public launcher.
fn venv_launcher(executable: &std::path::Path) -> Option<PathBuf> {
    let arg = PathBuf::from(env::args_os().next()?);
    let path = if arg.is_absolute() || arg.components().count() > 1 {
        std::path::absolute(arg).ok()?
    } else {
        env::split_paths(&env::var_os("PATH")?)
            .map(|dir| dir.join(&arg))
            .find(|path| executable_file(path))?
    };
    let path = std::path::absolute(path).ok()?;
    if path != executable
        && imre_ast::layout::InterpreterLayout::venv_config(&path).is_some()
        && path.canonicalize().ok()?.as_path() == executable
    {
        Some(path)
    } else {
        None
    }
}

/// Match PATH lookup for an executable, including a non-executable earlier namesake.
fn executable_file(path: &std::path::Path) -> bool {
    path.metadata().is_ok_and(|metadata| {
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            metadata.is_file() && metadata.permissions().mode() & 0o111 != 0
        }
        #[cfg(not(unix))]
        metadata.is_file()
    })
}

fn frozen_modules(value: &str) -> Result<bool, String> {
    match value {
        "on" | "" => Ok(true),
        "off" => Ok(false),
        _ => Err("-X frozen_modules and PYTHON_FROZEN_MODULES expect on or off".into()),
    }
}

fn operand(
    rest: &str,
    args: &mut impl Iterator<Item = OsString>,
    option: &str,
) -> Result<String, String> {
    if !rest.is_empty() {
        return Ok(rest.to_owned());
    }
    args.next()
        .ok_or_else(|| format!("{option} requires an argument"))?
        .into_string()
        .map_err(|_| format!("{option} requires a UTF-8 argument"))
}

/// Python 3.14 removes a shared literal space/tab prefix before compiling `-c`.
/// Lines that contain only those characters do not determine the prefix.
fn dedent(source: String) -> String {
    let lines = source
        .split('\n')
        .filter(|line| !line.trim_start_matches([' ', '\t']).is_empty());
    let margin = imre_ast::strings::common_indent(lines);
    if margin == 0 {
        return source;
    }
    let mut result = String::new();
    for (i, line) in source.split('\n').enumerate() {
        if i != 0 {
            result.push('\n');
        }
        if !line.trim_start_matches([' ', '\t']).is_empty() {
            result.push_str(&line[margin..]);
        }
    }
    result
}
