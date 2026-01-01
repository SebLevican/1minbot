# cogs/background_tasks.py
"""
Sistema de tareas en background para procesamiento no bloqueante
"""
import asyncio
import time
from typing import Callable, Any, Dict, Optional
from enum import Enum
from dataclasses import dataclass
import uuid


class TaskPriority(Enum):
    HIGH = 1      # Comandos del usuario (predict, stats, etc.)
    NORMAL = 2    # Procesamiento de mercado
    LOW = 3       # Tareas de mantenimiento (archivado, limpieza)


@dataclass
class BackgroundTask:
    """Representa una tarea en background"""
    id: str
    func: Callable
    args: tuple
    kwargs: Dict[str, Any]
    priority: TaskPriority
    created_at: float
    status: str = "pending"  # pending, running, completed, failed


class BackgroundTaskManager:
    """Manejador de tareas en background con sistema de colas"""
    
    def __init__(self, max_concurrent_tasks: int = 3):
        self.tasks_queue = asyncio.PriorityQueue()
        self.active_tasks: Dict[str, BackgroundTask] = {}
        self.completed_tasks = []
        self.is_running = False
        self.worker_tasks = []
        self.max_concurrent_tasks = max_concurrent_tasks
        self._lock = asyncio.Lock()
        
        # Estadísticas
        self.stats = {
            "tasks_processed": 0,
            "tasks_failed": 0,
            "avg_process_time": 0,
            "queue_size": 0
        }
    
    async def start(self, num_workers: int = 2):
        """Inicia los workers de tareas"""
        self.is_running = True
        
        # Crear workers
        for i in range(num_workers):
            worker = asyncio.create_task(self._worker(i + 1))
            self.worker_tasks.append(worker)
        
        print(f"✅ Background task manager iniciado con {num_workers} workers")
    
    async def stop(self):
        """Detiene los workers de tareas"""
        self.is_running = False
        
        # Cancelar todos los workers
        for worker in self.worker_tasks:
            worker.cancel()
        
        # Esperar que terminen
        if self.worker_tasks:
            await asyncio.gather(*self.worker_tasks, return_exceptions=True)
        
        print("⏹️ Background task manager detenido")
    
    async def add_task(self, func: Callable, *args, 
                      priority: TaskPriority = TaskPriority.NORMAL, 
                      **kwargs) -> str:
        """
        Agrega una tarea a la cola
        
        Args:
            func: Función a ejecutar
            priority: Prioridad de la tarea
            *args, **kwargs: Argumentos para la función
        
        Returns:
            task_id: ID de la tarea para seguimiento
        """
        task_id = str(uuid.uuid4())[:8]
        task = BackgroundTask(
            id=task_id,
            func=func,
            args=args,
            kwargs=kwargs,
            priority=priority,
            created_at=time.time()
        )
        
        # Agregar a cola (prioridad más baja = más importante)
        await self.tasks_queue.put((priority.value, task))
        
        async with self._lock:
            self.active_tasks[task_id] = task
            self.stats["queue_size"] = self.tasks_queue.qsize()
        
        print(f"📝 Tarea encolada: {task_id} ({priority.name}) - {func.__name__}")
        return task_id
    
    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene el estado de una tarea"""
        async with self._lock:
            if task_id in self.active_tasks:
                task = self.active_tasks[task_id]
                return {
                    "id": task.id,
                    "status": task.status,
                    "priority": task.priority.name,
                    "age": time.time() - task.created_at,
                    "function": task.func.__name__
                }
            
            # Buscar en completadas
            for task in self.completed_tasks:
                if task.id == task_id:
                    return {
                        "id": task.id,
                        "status": task.status,
                        "priority": task.priority.name,
                        "age": time.time() - task.created_at,
                        "completed": True
                    }
        
        return None
    
    async def get_stats(self) -> Dict[str, Any]:
        """Obtiene estadísticas del task manager"""
        async with self._lock:
            stats = self.stats.copy()
            stats["active_tasks"] = len(self.active_tasks)
            stats["completed_tasks"] = len(self.completed_tasks)
            stats["queue_size"] = self.tasks_queue.qsize()
            stats["workers"] = len(self.worker_tasks)
        
        return stats
    
    async def _worker(self, worker_id: int):
        """Worker que procesa tareas de la cola"""
        print(f"👷 Worker {worker_id} iniciado")
        
        while self.is_running:
            try:
                # Obtener tarea de la cola (con timeout para poder verificar is_running)
                try:
                    priority, task = await asyncio.wait_for(
                        self.tasks_queue.get(),
                        timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue
                
                # Actualizar estado
                async with self._lock:
                    task.status = "running"
                
                print(f"👷 Worker {worker_id} procesando: {task.id} - {task.func.__name__}")
                start_time = time.time()
                
                try:
                    # Ejecutar la tarea
                    if asyncio.iscoroutinefunction(task.func):
                        await task.func(*task.args, **task.kwargs)
                    else:
                        # Si no es async, ejecutar en thread pool
                        await asyncio.to_thread(task.func, *task.args, **task.kwargs)
                    
                    # Marcar como completada
                    async with self._lock:
                        task.status = "completed"
                        processing_time = time.time() - start_time
                        
                        # Actualizar estadísticas
                        self.stats["tasks_processed"] += 1
                        
                        # Mover de activas a completadas
                        if task.id in self.active_tasks:
                            del self.active_tasks[task.id]
                        
                        # Mantener historial limitado
                        self.completed_tasks.append(task)
                        if len(self.completed_tasks) > 100:
                            self.completed_tasks = self.completed_tasks[-100:]
                        
                        # Calcular tiempo promedio
                        total_tasks = self.stats["tasks_processed"] + self.stats["tasks_failed"]
                        if total_tasks > 0:
                            self.stats["avg_process_time"] = (
                                self.stats["avg_process_time"] * (total_tasks - 1) + processing_time
                            ) / total_tasks
                    
                    print(f"✅ Worker {worker_id} completó: {task.id} en {processing_time:.2f}s")
                    
                except asyncio.CancelledError:
                    # Re-lanzar para manejo externo
                    raise
                    
                except Exception as e:
                    print(f"❌ Worker {worker_id} error en {task.id}: {e}")
                    
                    async with self._lock:
                        task.status = f"failed: {str(e)[:50]}"
                        self.stats["tasks_failed"] += 1
                        
                        if task.id in self.active_tasks:
                            del self.active_tasks[task.id]
                
                finally:
                    self.tasks_queue.task_done()
                    async with self._lock:
                        self.stats["queue_size"] = self.tasks_queue.qsize()
                    
            except asyncio.CancelledError:
                print(f"👷 Worker {worker_id} cancelado")
                break
                
            except Exception as e:
                print(f"❌ Error en worker {worker_id}: {e}")
                await asyncio.sleep(5)  # Esperar antes de reintentar
        
        print(f"👷 Worker {worker_id} finalizado")