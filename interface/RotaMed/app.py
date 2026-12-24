"""Inicializa o backend FastAPI e disponibiliza o frontend React."""

import sys
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

# Diretório da interface
BASE_DIR = Path(__file__).resolve().parent

# Diretório raiz do repositório
ROOT_DIR = BASE_DIR.parent.parent

# Diretório que contém os módulos do backend
SRC_DIR = ROOT_DIR / "src"

# Adiciona os módulos do backend ao caminho do Python
sys.path.insert(0, str(SRC_DIR))

# Importa a aplicação FastAPI
from medical_routes_api.main import app

# Diretório do frontend React compilado
FRONTEND_DIR = BASE_DIR / "frontend" / "dist"

# Disponibiliza a interface
app.mount(
    "/",
    StaticFiles(directory=str(FRONTEND_DIR), html=True),
    name="frontend"
)

# Inicializa o servidor
if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=3000
    )