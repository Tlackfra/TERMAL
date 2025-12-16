from flask import Flask, render_template, jsonify, request, send_file
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import cv2
import numpy as np
import base64
from datetime import datetime
import threading
import time
import os

from models import db, ThermalZone, TemperatureMeasurement, Alarm, SystemSetting
from thermal_processor import ThermalProcessor
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
Config.init_app(app)

CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")
db.init_app(app)

# Инициализация обработчика тепловизора
thermal_processor = ThermalProcessor(app)

# Глобальные переменные для хранения состояния
current_temperatures = {}
active_alarms = []
system_status = "normal"

@app.route('/')
def index():
    """Главная страница"""
    return render_template('index.html')

@app.route('/api/health')
def health_check():
    """Проверка состояния системы"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'camera_connected': thermal_processor.camera is not None,
        'system_status': system_status
    })

@app.route('/api/thermal/zones', methods=['GET', 'POST'])
def manage_zones():
    """Управление температурными зонами"""
    if request.method == 'GET':
        zones = ThermalZone.query.all()
        return jsonify([zone.to_dict() for zone in zones])
    
    elif request.method == 'POST':
        data = request.json
        
        zone = ThermalZone(
            name=data['name'],
            x=data.get('x', 100),
            y=data.get('y', 100),
            width=data.get('width', 100),
            height=data.get('height', 100),
            warning_temp=data.get('warning_temp', 50.0),
            alarm_temp=data.get('alarm_temp', 70.0),
            emissivity=data.get('emissivity', 0.95)
        )
        
        db.session.add(zone)
        db.session.commit()
        
        return jsonify(zone.to_dict()), 201

@app.route('/api/thermal/zones/<int:zone_id>', methods=['PUT', 'DELETE'])
def manage_zone(zone_id):
    """Управление конкретной зоной"""
    zone = ThermalZone.query.get_or_404(zone_id)
    
    if request.method == 'PUT':
        data = request.json
        
        zone.name = data.get('name', zone.name)
        zone.x = data.get('x', zone.x)
        zone.y = data.get('y', zone.y)
        zone.width = data.get('width', zone.width)
        zone.height = data.get('height', zone.height)
        zone.warning_temp = data.get('warning_temp', zone.warning_temp)
        zone.alarm_temp = data.get('alarm_temp', zone.alarm_temp)
        zone.emissivity = data.get('emissivity', zone.emissivity)
        zone.updated_at = datetime.utcnow()
        
        db.session.commit()
        return jsonify(zone.to_dict())
    
    elif request.method == 'DELETE':
        db.session.delete(zone)
        db.session.commit()
        return jsonify({'message': 'Zone deleted'}), 200

@app.route('/api/temperature/current')
def get_current_temperatures():
    """Получение текущих температур"""
    zones = ThermalZone.query.all()
    result = []
    
    for zone in zones:
        last_measurement = TemperatureMeasurement.query.filter_by(
            zone_id=zone.id
        ).order_by(TemperatureMeasurement.measurement_time.desc()).first()
        
        if last_measurement:
            result.append({
                'zone_id': zone.id,
                'zone_name': zone.name,
                'temperature': float(last_measurement.temperature),
                'status': last_measurement.status,
                'timestamp': last_measurement.measurement_time.isoformat()
            })
    
    return jsonify(result)

@app.route('/api/alarms/active')
def get_active_alarms():
    """Получение активных тревог"""
    alarms = Alarm.query.filter_by(acknowledged=False).order_by(
        Alarm.created_at.desc()
    ).limit(50).all()
    
    return jsonify([alarm.to_dict() for alarm in alarms])

@app.route('/api/alarms/history')
def get_alarm_history():
    """Получение истории тревог"""
    limit = request.args.get('limit', 100, type=int)
    
    alarms = Alarm.query.order_by(
        Alarm.created_at.desc()
    ).limit(limit).all()
    
    return jsonify([alarm.to_dict() for alarm in alarms])

@app.route('/api/alarms/<int:alarm_id>/acknowledge', methods=['POST'])
def acknowledge_alarm(alarm_id):
    """Подтверждение тревоги"""
    alarm = Alarm.query.get_or_404(alarm_id)
    alarm.acknowledged = True
    alarm.acknowledged_at = datetime.utcnow()
    
    db.session.commit()
    
    # Отправляем уведомление через WebSocket
    socketio.emit('alarm_acknowledged', {'alarm_id': alarm_id})
    
    return jsonify(alarm.to_dict())

@app.route('/api/camera/snapshot')
def capture_snapshot():
    """Создание снимка с камеры"""
    try:
        # Генерируем тепловое изображение
        thermal_colored, thermal_map = thermal_processor.generate_thermal_image()
        
        # Конвертируем в base64
        _, buffer = cv2.imencode('.jpg', thermal_colored)
        image_base64 = base64.b64encode(buffer).decode('utf-8')
        
        return jsonify({
            'image': f'data:image/jpeg;base64,{image_base64}',
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/camera/ptz/<action>', methods=['POST'])
def ptz_control(action):
    """Управление PTZ камерой"""
    actions = ['up', 'down', 'left', 'right', 'zoom_in', 'zoom_out', 'stop']
    
    if action not in actions:
        return jsonify({'error': 'Invalid action'}), 400
    
    # В реальной системе здесь будет команда к камере
    # Для демонстрации просто возвращаем успех
    return jsonify({
        'action': action,
        'status': 'success',
        'timestamp': datetime.utcnow().isoformat()
    })

@app.route('/api/system/start')
def start_system():
    """Запуск системы мониторинга"""
    thermal_processor.start_processing()
    
    socketio.emit('system_status', {'status': 'started'})
    
    return jsonify({
        'status': 'started',
        'message': 'Thermal monitoring started'
    })

@app.route('/api/system/stop')
def stop_system():
    """Остановка системы мониторинга"""
    thermal_processor.stop_processing()
    
    socketio.emit('system_status', {'status': 'stopped'})
    
    return jsonify({
        'status': 'stopped',
        'message': 'Thermal monitoring stopped'
    })

@app.route('/api/statistics')
def get_statistics():
    """Получение статистики системы"""
    zones = ThermalZone.query.count()
    active_alarms = Alarm.query.filter_by(acknowledged=False).count()
    total_measurements = TemperatureMeasurement.query.count()
    
    # Получаем последние измерения
    recent_measurements = TemperatureMeasurement.query.order_by(
        TemperatureMeasurement.measurement_time.desc()
    ).limit(10).all()
    
    return jsonify({
        'zones_count': zones,
        'active_alarms': active_alarms,
        'total_measurements': total_measurements,
        'system_status': system_status,
        'recent_measurements': [
            {
                'zone_id': m.zone_id,
                'temperature': float(m.temperature),
                'status': m.status,
                'time': m.measurement_time.isoformat()
            } for m in recent_measurements
        ]
    })

@socketio.on('connect')
def handle_connect():
    """Обработка подключения WebSocket клиента"""
    print(f'Client connected: {request.sid}')
    emit('connection_status', {'status': 'connected'})

@socketio.on('disconnect')
def handle_disconnect():
    """Обработка отключения WebSocket клиента"""
    print(f'Client disconnected: {request.sid}')

# Фоновая задача для отправки обновлений температуры
def temperature_updater():
    """Фоновая задача для обновления температур через WebSocket"""
    while True:
        try:
            zones = ThermalZone.query.all()
            
            for zone in zones:
                last_measurement = TemperatureMeasurement.query.filter_by(
                    zone_id=zone.id
                ).order_by(TemperatureMeasurement.measurement_time.desc()).first()
                
                if last_measurement:
                    socketio.emit('temperature_update', {
                        'zone_id': zone.id,
                        'temperature': float(last_measurement.temperature),
                        'status': last_measurement.status,
                        'timestamp': last_measurement.measurement_time.isoformat()
                    })
            
            time.sleep(5)  # Обновление каждые 5 секунд
            
        except Exception as e:
            print(f"Error in temperature updater: {e}")
            time.sleep(10)

# Запуск фоновых задач при старте
with app.app_context():
    db.create_all()
    
    # Запускаем обновление температур в фоне
    thread = threading.Thread(target=temperature_updater, daemon=True)
    thread.start()

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)