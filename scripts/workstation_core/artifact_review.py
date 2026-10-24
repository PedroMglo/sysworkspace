"""Copy explicitly supplied pinned bytes into a private parser snapshot."""
import hashlib
import os
import stat

from .paths import safe_path


def snapshot(artifact, destination, *, size, sha256):
    artifact = artifact.absolute()
    safe_path(artifact.parent, artifact.name)
    safe_path(destination.parent, destination.name)
    descriptor = os.open(artifact, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    digest, copied = hashlib.sha256(), 0
    with os.fdopen(descriptor, 'rb') as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != size:
            raise ValueError('Artifact must be a regular file with the pinned size')
        output_fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(output_fd, 'wb') as output:
            while block := source.read(min(1024 * 1024, size - copied + 1)):
                copied += len(block)
                if copied > size:
                    raise ValueError('Artifact changed size while reading')
                digest.update(block)
                output.write(block)
    if copied != size or digest.hexdigest() != sha256:
        raise ValueError('Pinned artifact hash or size mismatch')
