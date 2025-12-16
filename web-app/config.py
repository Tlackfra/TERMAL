import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Настройки тепловизора
    WARNING_TEMP = float(os.getenv('WARNING_TEMP', 50))
    ALARM_TEMP = float(os.getenv('ALARM_TEMP', 70))
    THERMAL_CAMERA_IP = os.getenv('CAMERA_IP', '192.168.0.121')
    THERMAL_USERNAME = os.getenv('THERMAL_USERNAME', 'Admin')
    THERMAL_PASSWORD = os.getenv('THERMAL_PASSWORD', '1234')
    
    # Настройки OPC UA
    OPCUA_ENDPOINT = os.getenv('OPCUA_ENDPOINT', 'opc.tcp://localhost:4840')
    OPCUA_NAMESPACE = 'http://thermal-monitoring.com'
    
    # Пути для хранения данных
    SNAPSHOTS_DIR = '/app/data/snapshots'
    LOGS_DIR = '/app/data/logs'
    
    # Интервалы
    MEASUREMENT_INTERVAL = 5  # секунды
    ALARM_CHECK_INTERVAL = 10  # секунды
    
    @classmethod
    def init_app(cls, app):
        # Создание директорий если не существуют
        os.makedirs(cls.SNAPSHOTS_DIR, exist_ok=True)
        os.makedirs(cls.LOGS_DIR, exist_ok=True)