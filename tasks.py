import base64

import cv2
import numpy as np
from cv2 import dnn_superres

import config
from app import celery

scaler = dnn_superres.DnnSuperResImpl_create()
scaler.readModel(config.MODEL_PATH)
scaler.setModel("edsr", 2)

ENCODE_EXT = {
    'jpg': '.jpg',
    'jpeg': '.jpg',
    'png': '.png',
    'bmp': '.bmp',
    'tiff': '.tiff',
    'tif': '.tiff',
}


def upscale(image_bytes, extension):
    """
    :param image_bytes: изображение в памяти
    :param extension: расширение файла
    :return: обработанное изображение в памяти
    """
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    result = scaler.upsample(image)
    encode_ext = ENCODE_EXT[extension.lower()]
    success, buffer = cv2.imencode(encode_ext, result)
    if not success:
        raise ValueError('Не удалось закодировать изображение')
    return buffer.tobytes()


@celery.task()
def upscale_task(image_b64, extension):
    image_bytes = base64.b64decode(image_b64)
    result = upscale(image_bytes, extension)
    return base64.b64encode(result).decode('ascii')
