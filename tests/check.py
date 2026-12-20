"""Build and run the public Async client in a fresh local Gritpack workspace."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    tools = Path(__file__).resolve().parents[2] / "oberon-ecosystem/toolchain"
    if not args.compiler:
        args.compiler = Path(subprocess.check_output([tools, "compiler"], text=True).strip())
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        compiler = work / "oberon"
        shutil.copy2(args.compiler, compiler)
        print("Compiler SHA-256", hashlib.sha256(compiler.read_bytes()).hexdigest(), flush=True)
        for package, name in ((root.parent / "oberon-reactor", "reactor"), (root, "async"), (root / "tests", "client")):
            dest = work / name
            shutil.copytree(package / "src", dest / "src")
            shutil.copy2(package / "gritpack.toml", dest)
        shutil.copy2(root / "README.md", work / "async")
        subprocess.run(["gritpack", "workspace", "init"], cwd=work, check=True)
        for label, flags in (("debug", []), ("optimized", ["-O"]), ("heap-free", ["-O", "--heap", "none"])):
            app = work / "async-check"
            subprocess.run([compiler, "build", ".", *flags, "-o", app], cwd=work, check=True)
            subprocess.run([app], cwd=work, check=True, timeout=30)
            print(f"{label} passed tasks, futures, deadlines, cancellation and drain", flush=True)


if __name__ == "__main__":
    main()
