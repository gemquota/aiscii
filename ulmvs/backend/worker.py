import os
from celery import Celery
from ulmvs_engine import process_video
import redis
import json

# Setup Celery
# Redis URL: redis://localhost:6379/0
celery_app = Celery('ulmvs_worker', broker='redis://localhost:6379/0', backend='redis://localhost:6379/0')

# Setup Redis Client for Pub/Sub updates
redis_client = redis.Redis(host='localhost', port=6379, db=0)

@celery_app.task(bind=True)
def run_ulmvs_pipeline(self, video_path):
    task_id = self.request.id
    
    def progress_callback(status):
        # Publish to Redis channel "task_updates:{task_id}"
        message = json.dumps({"status": status})
        redis_client.publish(f"task_updates:{task_id}", message)
        # Also update Celery state
        self.update_state(state='PROGRESS', meta={'status': status})

    try:
        progress_callback("Pipeline Started...")
        output_file = process_video(video_path, update_callback=progress_callback)
        progress_callback("Done")
        return {"result": output_file}
    except Exception as e:
        progress_callback(f"Error: {str(e)}")
        raise e
