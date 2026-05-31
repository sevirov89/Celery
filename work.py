import datetime
import time
import requests


start = datetime.datetime.now()
print('Запускаем метод post')
response = requests.post('http://127.0.0.1:5000/upscale', files={
    'file': open('lama_300px.png', 'rb')
}).json()
task_id = response['task_id']
print(task_id)
print('\nЗапускаем метод get')
status = 'PENDING'
while status == 'PENDING':
    response = requests.get(f'http://127.0.0.1:5000/tasks/{task_id}')
    response = response.json()
    print(response)
    status = response['status']
    if status == 'PENDING':
        time.sleep(1)
print(response)
print('\nЗапускаем второй метод get')
file_url = response['file']
response = requests.get(f'http://127.0.0.1:5000{file_url}')
print('Готово! Обработанное изображение получено')
print(f'Времени затрачено: {datetime.datetime.now() - start}')
