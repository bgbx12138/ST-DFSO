"""Compile the frozen experiment layers on top of the Maven build."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "target"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def base_entries():
    classes = TARGET / "classes"
    jars = sorted((TARGET / "dependency").glob("*.jar"))
    if not classes.is_dir() or not jars:
        raise RuntimeError("Run mvn -q compile dependency:copy-dependencies first.")
    return (classes, *jars)


def classpath(*entries):
    return os.pathsep.join(str(f) for f in entries)


def verify(entries, expected):
    for relative, digest in expected.items():
        artifact = next((d / relative for d in entries if (d / relative).is_file()), None)
        if artifact is None or sha(artifact) != digest:
            raise RuntimeError(f"Java class differs from the registered Java 11 build: {relative}")


def compile_layer(base, name, sources, parent_classpath, expected, javac):
    dest = base / name
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=base, prefix=name + "-") as td:
            compiled = Path(td) / "classes"
            compiled.mkdir()
            subprocess.run(
                [
                    javac,
                    "--release",
                    "11",
                    "-encoding",
                    "UTF-8",
                    "-cp",
                    parent_classpath,
                    "-d",
                    str(compiled),
                    *(str(s) for s in sources),
                ],
                cwd=ROOT,
                check=True,
            )
            verify((compiled,), expected)
            compiled.replace(dest)
    verify((dest,), expected)
    return dest


def build():
    freeze = json.loads((ROOT / "experiment_freeze.json").read_text("utf8"))
    entries = base_entries()
    javac = shutil.which("javac")
    if javac is None:
        raise RuntimeError("Use Java 11 and make javac available on PATH.")
    base = TARGET / "overlays"
    base.mkdir(exist_ok=True)
    # The frozen overlay used javac's default debug flags. The remaining
    # classes were built by Maven and retain that compiler configuration.
    cb_sources = [ROOT / "src/main/java" / s for s in freeze["cb_overlay_source_files"]]
    cb = compile_layer(
        base, "cb", cb_sources, classpath(*entries), freeze["frozen_cb_classes_sha256"], javac
    )
    common = (cb, *entries)
    archived = freeze["formal_effective_classes_sha256"]
    verify(common, archived)
    results = {
        "formal_effective_classes": len(archived),
        "frozen_cb_overlay_classes": len(freeze["frozen_cb_classes_sha256"]),
    }
    for name, key in (
        ("controls", "control_overlay_classes_sha256"),
        ("ablation", "ablation_classes_sha256"),
    ):
        sources = sorted((ROOT / "src" / "overlays" / name / "java").rglob("*.java"))
        expected = freeze[key]
        layer = compile_layer(base, name, sources, classpath(*common), expected, javac)
        verify((layer, *common), dict(archived, **expected))
        results[name + "_frozen_classes"] = len(expected)
    return results


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
