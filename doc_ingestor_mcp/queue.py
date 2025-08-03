"""
Simple in-memory queue system for doc-ingestor-mcp
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Optional, Any
from .utils import generate_job_id


class JobStatus(Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Job:
    id: str
    source: str
    pipeline: str
    options: Dict[str, Any] = field(default_factory=dict)
    status: JobStatus = JobStatus.QUEUED
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[str] = None
    error: Optional[str] = None


class JobQueue:
    """Simple in-memory job queue with status tracking"""
    
    def __init__(self, max_size: int = 3):
        self.max_size = max_size
        self.queue = asyncio.Queue(maxsize=max_size)
        self.jobs: Dict[str, Job] = {}
        self.processing_jobs: Dict[str, Job] = {}
        self.logger = logging.getLogger(__name__)
        
    def create_job(self, source: str, pipeline: str, options: Dict[str, Any] = None) -> str:
        """Create a new job and add it to the queue"""
        job_id = generate_job_id()
        job = Job(
            id=job_id,
            source=source,
            pipeline=pipeline,
            options=options or {}
        )
        
        self.jobs[job_id] = job
        self.logger.info(f"Created job {job_id} for source: {source}")
        return job_id
    
    async def submit_job(self, job_id: str) -> bool:
        """Submit a job to the processing queue"""
        if job_id not in self.jobs:
            return False
        
        job = self.jobs[job_id]
        try:
            await self.queue.put(job)
            self.logger.info(f"Job {job_id} submitted to queue")
            return True
        except asyncio.QueueFull:
            job.status = JobStatus.FAILED
            job.error = "Queue is full"
            self.logger.warning(f"Job {job_id} rejected - queue full")
            return False
    
    async def get_next_job(self) -> Optional[Job]:
        """Get the next job from the queue"""
        try:
            job = await self.queue.get()
            job.status = JobStatus.PROCESSING
            job.started_at = datetime.now()
            self.processing_jobs[job.id] = job
            self.logger.info(f"Job {job.id} started processing")
            return job
        except Exception as e:
            self.logger.error(f"Error getting next job: {e}")
            return None
    
    def complete_job(self, job_id: str, result: str) -> None:
        """Mark job as completed with result"""
        if job_id in self.processing_jobs:
            job = self.processing_jobs.pop(job_id)
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            job.result = result
            self.logger.info(f"Job {job_id} completed successfully")
    
    def fail_job(self, job_id: str, error: str) -> None:
        """Mark job as failed with error"""
        if job_id in self.processing_jobs:
            job = self.processing_jobs.pop(job_id)
        elif job_id in self.jobs:
            job = self.jobs[job_id]
        else:
            return
        
        job.status = JobStatus.FAILED
        job.completed_at = datetime.now()
        job.error = error
        self.logger.error(f"Job {job_id} failed: {error}")
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job status information"""
        if job_id not in self.jobs:
            return None
        
        job = self.jobs[job_id]
        return {
            "id": job.id,
            "source": job.source,
            "pipeline": job.pipeline,
            "status": job.status.value,
            "created_at": job.created_at.isoformat(),
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "error": job.error
        }
    
    def get_queue_info(self) -> Dict[str, Any]:
        """Get queue status information"""
        return {
            "queue_size": self.queue.qsize(),
            "max_size": self.max_size,
            "processing_jobs": len(self.processing_jobs),
            "total_jobs": len(self.jobs)
        }
    
    def cleanup_old_jobs(self, max_jobs: int = 100) -> None:
        """Clean up old completed jobs to prevent memory growth"""
        if len(self.jobs) <= max_jobs:
            return
        
        # Keep only the most recent jobs
        sorted_jobs = sorted(
            self.jobs.items(),
            key=lambda x: x[1].created_at,
            reverse=True
        )
        
        jobs_to_keep = dict(sorted_jobs[:max_jobs])
        old_job_count = len(self.jobs) - len(jobs_to_keep)
        self.jobs = jobs_to_keep
        
        if old_job_count > 0:
            self.logger.info(f"Cleaned up {old_job_count} old jobs")