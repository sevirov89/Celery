import base64
from io import BytesIO

import cv2
import numpy as np
from celery import Celery
from celery.result import AsyncResult
from flask import Flask, jsonify, make_response, request, send_file
from flask.views import MethodView

import config

app = Flask(__name__)
celery = Celery(
    app.name,
    backend=config.CELERY_RESULT_BACKEND,
    broker=config.CELERY_BROKER_URL,
)
celery.conf.update(app.config)


class ContextTask(celery.Task):
    def __call__(self, *args, **kwargs):
        with app.app_context():
            return self.run(*args, **kwargs)


celery.Task = ContextTask

processed_files = {}
task_files = {}


def allowed_extension(filename):
    if '.' not in filename:
        return False
    return filename.rsplit('.', 1)[1].lower() in config.ALLOWED_EXTENSIONS


def validate_image(file):
    if not file or not file.filename:
        return False, None, 'Файл не передан'
    if not allowed_extension(file.filename):
        return False, None, 'Допустимы только JPG, PNG, BMP и TIFF'
    image_bytes = file.read()
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        return False, None, 'Некорректный файл изображения'
    extension = file.filename.rsplit('.', 1)[1].lower()
    return True, image_bytes, extension


def get_output_name(filename):
    name, extension = filename.rsplit('.', 1)
    return f'{name}_upscaled.{extension}'


class Upscale(MethodView):
    def post(self):
        file = request.files.get('file')
        valid, image_bytes, data = validate_image(file)
        if not valid:
            return jsonify({'error': data}), 400
        output_name = get_output_name(file.filename)
        image_b64 = base64.b64encode(image_bytes).decode('ascii')
        from tasks import upscale_task

        task = upscale_task.delay(image_b64, data)
        task_files[task.id] = output_name
        return make_response(jsonify({'task_id': task.id}), 202)


class TaskStatus(MethodView):
    def get(self, task_id):
        task = AsyncResult(task_id, app=celery)
        response = {'status': task.status}
        if task.status == 'SUCCESS':
            output_name = task_files[task_id]
            processed_files[output_name] = base64.b64decode(task.result)
            response['file'] = f'/processed/{output_name}'
        return jsonify(response)


class Processed(MethodView):
    def get(self, file_name):
        image_bytes = processed_files.get(file_name)
        if image_bytes is None:
            return jsonify({'error': 'Файл не найден'}), 404
        return send_file(BytesIO(image_bytes), download_name=file_name)


app.add_url_rule('/upscale', view_func=Upscale.as_view('upscale'), methods=['POST'])
app.add_url_rule('/tasks/<string:task_id>', view_func=TaskStatus.as_view('task_status'), methods=['GET'])
app.add_url_rule('/processed/<string:file_name>', view_func=Processed.as_view('processed'), methods=['GET'])


import tasks  # noqa: F401, E402

if __name__ == '__main__':
    app.run()
