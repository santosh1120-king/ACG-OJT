# Import asyncio for asynchronous process execution.
import asyncio
# Import time for measuring command duration in milliseconds.
import time
# Import application settings containing Docker image name and execution timeout limits.
from config import settings
# Import CommandResult model to structure execution outputs.
from models.agent import CommandResult
# Import CommandPolicy to validate commands before starting Docker.
from agent.executor.command_policy import CommandPolicy


class DockerExecutor:
    """Run approved commands in a resource-limited, network-isolated Docker container."""

    async def run(self, command: str, repository_path: str, input_text: str | None = None) -> CommandResult:
        """Execute a shell command inside Docker, capturing output and enforcing timeouts."""
        # Check command safety before starting Docker.
        violation = CommandPolicy.validate(command)
        if violation:
            # Reject immediately if the command violates policy (exit code 126: command invoked cannot execute).
            return CommandResult(command=command, stderr=violation, exit_code=126)

        # Build the docker run invocation:
        # --rm: automatically clean up the container after exit
        # --network none: block all inbound and outbound network access
        # --memory 1g: cap RAM at 1GB
        # --cpus 1: restrict execution to 1 CPU core
        # -v <repository_path>:/workspace: bind-mount only the project workspace folder
        # -w /workspace: set the container working directory
        docker_command = [
            "docker", "run", "--rm", "--network", "none", "--memory", "1g",
            "--cpus", "1", "-v", f"{repository_path}:/workspace", "-w", "/workspace",
            settings.docker_image, "sh", "-lc", command,
        ]
        started = time.monotonic()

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
                stdout=stdout.decode(errors="replace"),
                stderr=stderr.decode(errors="replace"),
                exit_code=process.returncode,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        except asyncio.TimeoutError:
            # Kill process if it exceeds configured timeout (exit code 124: command timed out).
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
