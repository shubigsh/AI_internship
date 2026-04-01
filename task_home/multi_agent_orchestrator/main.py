import asyncio
import uuid
from enum import Enum
from typing import List, Dict, Optional

from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel

class Status(str, Enum):
    PENDING = "PENDING"
    PLANNING = "PLANNING"
    WRITING = "WRITING"
    REVIEWING = "REVIEWING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Task(BaseModel):
    id: str
    prompt: str
    status: Status = Status.PENDING
    subtasks: List[str] = []
    draft: str = ""
    feedback: str = ""
    result: str = ""
    error: Optional[str] = None
    attempts: int = 0


class CreateTaskRequest(BaseModel):
    prompt: str



async def planner(task: Task):
    await asyncio.sleep(1)

    task.subtasks = [
        f"Understand {task.prompt}",
        f"Write summary for {task.prompt}"
    ]
    return task


async def writer(task: Task):
    await asyncio.sleep(1)

    base = f"Draft based on: {', '.join(task.subtasks)}"

    if task.feedback:
        task.draft = base + f"\nUpdated using feedback: {task.feedback}"
    else:
        task.draft = base

    return task


async def reviewer(task: Task):
    await asyncio.sleep(1)

    task.attempts += 1

    if task.attempts >= 2:
        task.feedback = "Looks good."
        task.result = task.draft
    else:
        task.feedback = "Needs more detail."

    return task


class Orchestrator:
    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.max_attempts = 3

    async def run(self, task_id: str):
        task = self.tasks[task_id]

        try:
         
            task.status = Status.PLANNING
            await planner(task)

            while task.status != Status.COMPLETED:

                task.status = Status.WRITING
                await writer(task)

                task.status = Status.REVIEWING
                await reviewer(task)

                if task.result:
                    task.status = Status.COMPLETED
                elif task.attempts >= self.max_attempts:
                    task.result = task.draft
                    task.status = Status.COMPLETED

        except Exception as e:
            task.status = Status.FAILED
            task.error = str(e)


# -----------------------------
# FastAPI App
# -----------------------------
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import os

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    try:
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "<h1>index.html not found!</h1>"

orchestrator = Orchestrator()


@app.post("/task")
async def create_task(req: CreateTaskRequest, bg: BackgroundTasks):
    task_id = str(uuid.uuid4())

    task = Task(id=task_id, prompt=req.prompt)
    orchestrator.tasks[task_id] = task


    bg.add_task(orchestrator.run, task_id)

    return {"task_id": task_id, "status": task.status}


@app.get("/task/{task_id}")
async def get_task(task_id: str):
    task = orchestrator.tasks.get(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return task


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)