# Import asyncio for asynchronous process execution.
import asyncio
# Import time for measuring command duration in milliseconds.
import time
# Import uuid so each sandbox container gets a unique name we can stop on timeout.
from uuid import uuid4
# Import application settings containing Docker image name and execution timeout limits.
from config import settings
# Import CommandResult model to structure execution outputs.
from models.agent import CommandResult
# Import CommandPolicy to validate commands before starting Docker.
from agent.executor.command_policy import CommandPolicy

# Command output is capped so a runaway process cannot flood the database or the browser.
MAX_OUTPUT_CHARS = 20_000


def _clip(raw: bytes) -> str:
    """Decode process output and truncate it to a safe size."""
    text = raw.decode(errors="replace")
    if len(text) > MAX_OUTPUT_CHARS:
        return text[:MAX_OUTPUT_CHARS] + "\n… [output truncated]"
    return text


class DockerExecutor:
    """Run approved commands in a resource-limited, network-isolated Docker container."""

    async def is_available(self) -> bool:
        """Report whether the Docker CLI can reach a running daemon (used by the system status page)."""
        try:
            process = await asyncio.create_subprocess_exec(
                "docker", "info", stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(process.wait(), timeout=8)
            return process.returncode == 0
        except (FileNotFoundError, asyncio.TimeoutError, OSError):
            return False

    async def _stop_container(self, name: str):
        """Force-stop a named container; killing the `docker` CLI process alone would leave it running."""
        try:
            killer = await asyncio.create_subprocess_exec(
                "docker", "kill", name, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(killer.wait(), timeout=10)
        except (FileNotFoundError, asyncio.TimeoutError, OSError):
            pass

    async def run(self, command: str, repository_path: str, input_text: str | None = None) -> CommandResult:
        """Execute a shell command inside Docker, capturing output and enforcing timeouts."""
        # Check command safety before starting Docker.
        violation = CommandPolicy.validate(command)
        if violation:
            # Reject immediately if the command violates policy (exit code 126: command invoked cannot execute).
            return CommandResult(command=command, stderr=violation, exit_code=126)

        container_name = f"acg-sandbox-{uuid4().hex[:12]}"
        # Build the docker run invocation:
        # --rm: automatically clean up the container after exit
        # -i: keep stdin open so patches can be piped to `git apply -`
        # --network none: block all inbound and outbound network access
        # --memory 1g / --cpus 1 / --pids-limit 256: resource ceilings
        # --cap-drop ALL (+ the two file-ownership capabilities git needs on bind mounts) and no-new-privileges:
        #   remove Linux privileges the sandboxed command has no reason to hold
        # -v <repository_path>:/workspace: bind-mount only the project workspace folder
        docker_command = [
            "docker", "run", "--rm", "-i", "--name", container_name, "--network", "none", "--memory", "1g",
            "--cpus", "1", "--pids-limit", "256", "--cap-drop", "ALL",
            "--cap-add", "DAC_OVERRIDE", "--cap-add", "FOWNER",
            "--security-opt", "no-new-privileges",
            "-v", f"{repository_path}:/workspace", "-w", "/workspace",
            settings.docker_image, "sh", "-lc", command,
        ]
        started = time.monotonic()
        process = None

        try:
            # Spawn the Docker container subprocess asynchronously with standard I/O piped.
            process = await asyncio.create_subprocess_exec(
                *docker_command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            # Send optional stdin input and wait for process to finish or hit timeout.
            stdout, stderr = await asyncio.wait_for(
                process.communicate(input_text.encode() if input_text else None),
                timeout=settings.agent_command_timeout_seconds,
            )
            # Return successful completion result.
            return CommandResult(
                command=command,
                stdout=_clip(stdout),
                stderr=_clip(stderr),
                exit_code=process.returncode,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        except asyncio.TimeoutError:
            # Stop the container itself, then the CLI process (exit code 124: command timed out).
            await self._stop_container(container_name)
            process.kill()
            await process.wait()
            return CommandResult(
                command=command,
                stderr="Docker command timed out.",
                exit_code=124,
                timed_out=True,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        except FileNotFoundError:
            # Handle case where Docker daemon/CLI is not installed or available on host.
            return CommandResult(
                command=command,
                stderr="Docker is not installed or unavailable.",
                exit_code=127,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
