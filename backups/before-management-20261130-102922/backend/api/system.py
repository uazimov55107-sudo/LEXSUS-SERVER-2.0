import shutil
from fastapi import APIRouter
from backend.modules.monitoring import get_system_metrics

router = APIRouter(prefix="/api/v1", tags=["System"])


@router.get("/system")
def system():
    return get_system_metrics()


@router.get("/services")
def services():
    programs = {
        "Nginx": "nginx",
        "PostgreSQL": "psql",
        "MySQL": "mysql",
        "Docker": "docker",
        "Python": "python3",
        "Node.js": "node",
    }

    return {
        name: {
            "installed": shutil.which(command) is not None,
            "path": shutil.which(command)
        }
        for name, command in programs.items()
    }
