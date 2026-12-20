"""Explicit developer commands and owned process output."""
import json
import hashlib
import sys
import os
from pathlib import Path
from queue import Empty, Full, Queue
import shutil
import subprocess
from threading import Event, Thread

from .desk_files import file_signature, validated

CREATE_SUSPENDED = 0x00000004

RECIPES = {
    "python main.py": ("python", "main.py"),
    "npm start": ("npm", "start"),
    "npm run dev": ("npm", "run", "dev"),
    "flutter run": ("flutter", "run"),
    "npx expo start": ("npx", "expo", "start"),
    "python -m uvicorn main:app --reload": ("python", "-m", "uvicorn", "main:app", "--reload"),
}
SCRIPT_TYPES = {".py", ".ps1"}


def powershell_executable():
    windows = Path(os.environ.get("SystemRoot", "C:/Windows"))
    return windows / "System32/WindowsPowerShell/v1.0/powershell.exe"


def script_record(path, folder):
    script, cwd = validated(path), validated(folder)
    if script.suffix.lower() not in SCRIPT_TYPES or not script.is_file():
        raise ValueError("Choose an existing Python or PowerShell script.")
    if not cwd.is_dir():
        raise ValueError("Choose an existing working folder.")
    with script.open("rb") as source:
        digest=hashlib.file_digest(source,"sha256").hexdigest()
    return {"folder": str(cwd), "signature": file_signature(script), "digest":digest}


def script_command(path, approval):
    current = script_record(path, approval["folder"])
    if current != approval:
        raise ValueError("The script changed since approval. Approve it again before running it.")
    if Path(path).suffix.lower() == ".py":
        executable = Path(tool_executable("python.exe"))
        if not executable.is_absolute() or executable.suffix.lower() != ".exe":
            raise ValueError("An installed Python executable is required.")
        return [str(executable), "-u", str(path)]
    return [str(powershell_executable()), "-NoProfile", "-NonInteractive", "-File", str(path)]


def project_type(folder):
    folder = validated(folder)
    types = []
    for label, markers in {
        "Python": ("pyproject.toml", "requirements.txt", "main.py"),
        "Node.js": ("package.json",),
        "Flutter": ("pubspec.yaml",),
    }.items():
        for marker in markers:
            candidate = folder / marker
            if candidate.is_file():
                try:
                    checked = validated(candidate, [folder])
                except (ValueError, OSError):
                    continue
                types.append(label)
                if label=="Python" and checked.stat().st_size < 200000 and "fastapi" in checked.read_text(encoding="utf-8",errors="replace").lower():
                    types.append("FastAPI")
                if label == "Node.js" and checked.stat().st_size <= 1024**2:
                    try:
                        package = json.loads(checked.read_text(encoding="utf-8-sig"))
                        if isinstance(package,dict):
                            for dep,display in (("react","React"),("vite","Vite")):
                                if any(isinstance(package.get(k),dict) and dep in package[k] for k in ("dependencies","devDependencies")):
                                    types.append(display)
                        if isinstance(package, dict) and any(
                            isinstance(package.get(group), dict) and "expo" in package[group]
                            for group in ("dependencies", "devDependencies")
                        ):
                            types.append("Expo")
                    except (ValueError, OSError):
                        pass
                break
    return types


def tool_executable(name):
    if name in ("python", "python.exe") and not getattr(sys, "frozen", False):
        executable = Path(sys.executable).with_name("python.exe")
        if executable.is_file():
            return str(executable)
    for directory in os.get_exec_path():
        parent = Path(directory.strip('"'))
        if not parent.is_absolute():
            continue
        match = shutil.which(str(parent / name))
        if match:
            return match

    raise ValueError(f"{name} was not found on PATH.")


def tool_command(name, args=()):
    match = tool_executable(name)
    if Path(match).suffix.lower() in {".cmd", ".bat"}:
        if any(c in match for c in '&|<>^%!\r\n"'):
            raise ValueError("The tool has an unsupported batch launcher path.")
        shell = str(Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/cmd.exe")
        command = subprocess.list2cmdline([match, *args])
        return f'"{shell}" /d /s /c "{command}"'
    return [match, *args]


def project_command(recipe):
    if recipe not in RECIPES:
        raise ValueError("Choose a command from the project command list.")
    tool, *args = RECIPES[recipe]
    if tool == "python":
        args.insert(0, "-u")
    return tool_command(tool, args)


class WindowsJob:
    """Assign a suspended child to a kill-on-close job before starting any code."""
    def __init__(self, command, folder):
        import _winapi as api
        import ctypes as c
        import msvcrt
        from ctypes.wintypes import HANDLE, DWORD
        from contextlib import ExitStack

        class Limits(c.Structure):
            _fields_=[("process_time",c.c_int64),("job_time",c.c_int64),
                      ("flags",DWORD),("min_ws",c.c_size_t),("max_ws",c.c_size_t),
                      ("active",DWORD),("affinity",c.c_size_t),("priority",DWORD),
                      ("scheduling",DWORD),("io",c.c_uint64*6),("memory",c.c_size_t*4)]

        kernel=c.WinDLL("kernel32",use_last_error=True)
        kernel.CreateJobObjectW.restype=HANDLE
        kernel.SetInformationJobObject.argtypes=[HANDLE,c.c_int,c.c_void_p,DWORD]
        kernel.AssignProcessToJobObject.argtypes=[HANDLE,HANDLE]
        kernel.ResumeThread.argtypes=[HANDLE]
        kernel.ResumeThread.restype=DWORD
        kernel.TerminateJobObject.argtypes=[HANDLE,DWORD]
        self.kernel=kernel
        self.job=kernel.CreateJobObjectW(None,None)
        if not self.job:raise c.WinError(c.get_last_error())
        self.process=None
        read_fd=None
        try:
            limits=Limits(flags=0x2000)
            if not kernel.SetInformationJobObject(self.job,9,c.byref(limits),c.sizeof(limits)):
                raise c.WinError(c.get_last_error())
            with ExitStack() as handles:
                read_fd,write_fd=os.pipe()
                handles.callback(os.close,write_fd)
                devnull=handles.enter_context(open(os.devnull,"rb"))
                startup=subprocess.STARTUPINFO()
                startup.dwFlags=subprocess.STARTF_USESTDHANDLES
                startup.hStdInput=msvcrt.get_osfhandle(devnull.fileno())
                startup.hStdOutput=startup.hStdError=msvcrt.get_osfhandle(write_fd)
                allowed=[startup.hStdInput,startup.hStdOutput]
                for handle in allowed:os.set_handle_inheritable(handle,True)
                startup.lpAttributeList={"handle_list":allowed}
                line=command if isinstance(command,str) else subprocess.list2cmdline(command)
                self.process,thread,_,_=api.CreateProcess(None,line,None,None,True,
                    CREATE_SUSPENDED|subprocess.CREATE_NO_WINDOW,None,str(folder),startup)
                handles.callback(api.CloseHandle,thread)
                if not kernel.AssignProcessToJobObject(self.job,self.process):
                    error=c.WinError(c.get_last_error())
                    api.TerminateProcess(self.process,1)
                    raise error
                if kernel.ResumeThread(thread)==0xffffffff:
                    raise c.WinError(c.get_last_error())
            self.stdout=os.fdopen(read_fd,"r",encoding="utf-8",errors="replace")
        except BaseException:
            if read_fd is not None:os.close(read_fd)
            self.close()
            raise

    def poll(self):
        import _winapi as api
        if api.WaitForSingleObject(self.process,0)!=api.WAIT_TIMEOUT:
            return api.GetExitCodeProcess(self.process)

    def terminate(self):
        self.kernel.TerminateJobObject(self.job,1)

    def close(self):
        import _winapi as api
        api.CloseHandle(self.job)
        if self.process is not None:api.CloseHandle(self.process)


def stream_project(command, folder, cancel, emit, *, check=False):
    folder = validated(folder)
    if cancel.is_set():
        return "Project command cancelled."
    if os.name == "nt":
        job = WindowsJob(command, folder)
    else:
        raise ValueError("Project command execution is available on Windows.")
    queue = Queue(maxsize=128)
    stop = Event()

    def read():
        with job.stdout as source:
            while not stop.is_set():
                line = source.readline(8192)
                while not stop.is_set():
                    try:
                        queue.put(line, timeout=0.1)
                        break
                    except Full:
                        continue
                if not line:
                    break

    reader = Thread(target=read, daemon=True)
    reader.start()
    try:
        while not cancel.is_set():
            try:
                line = queue.get(timeout=0.1)
            except Empty:
                continue
            if line:
                emit(line.rstrip("\r\n"))
            else:
                while not cancel.is_set():
                    code = job.poll()
                    if code is not None:
                        if check and code:
                            raise RuntimeError(f"Command exited with code {code}.")
                        return f"Project command exited with code {code}."
                    cancel.wait(0.1)
        job.terminate()
        return "Project command cancelled."
    finally:
        stop.set()
        job.close()
        reader.join(timeout=1)
