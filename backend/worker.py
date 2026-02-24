import os
from celery import Celery
from ulmvs_engine import process_video
import redis
import json

# Setup Celery
celery_app = Celery('ulmvs_worker', broker='redis://localhost:6379/0', backend='redis://localhost:6379/0')

# Setup Redis Client for Pub/Sub updates
redis_client = redis.Redis(host='localhost', port=6379, db=0)

@celery_app.task(bind=True)
def run_ulmvs_pipeline(self, source_path, config=None, title="unknown", is_folder=False):
    task_id = self.request.id
    
    def progress_callback(status):
        message = json.dumps({"status": status})
        redis_client.publish(f"task_updates:{task_id}", message)
        self.update_state(state='PROGRESS', meta={'status': status})

    try:
        progress_callback("Pipeline Started...")
        if is_folder:
            output_file = process_local_folder(source_path, task_id, update_callback=progress_callback, config=config)
        else:
            output_file = process_video(source_path, task_id, update_callback=progress_callback, config=config, title=title)
        progress_callback("Done")
        return {"result": output_file}
    except Exception as e:
        progress_callback(f"Error: {str(e)}")
        raise e
