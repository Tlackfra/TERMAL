import cv2
import numpy as np
from datetime import datetime
import os
import threading
import time
from models import db, ThermalZone, TemperatureMeasurement, Alarm, Snapshot
from config import Config

class ThermalProcessor:
    def __init__(self, app):
        self.app = app
        self.camera = None
        self.is_processing = False
        self.zones = []
        self.last_alarm_check = {}
        
    def connect_camera(self):
        """Подключение к тепловизионной камере"""
        try:
            # Для симуляции используем генерацию тепловой карты
            # В реальном случае: подключение к IP-камере по RTSP
            # cap = cv2.VideoCapture(f'rtsp://{Config.THERMAL_USERNAME}:{Config.THERMAL_PASSWORD}@{Config.THERMAL_CAMERA_IP}/stream1')
            
            print("Подключение к тепловизионной камере...")
            # Имитация успешного подключения
            self.camera = True
            return True
        except Exception as e:
            print(f"Ошибка подключения к камере: {e}")
            return False
    
    def generate_thermal_image(self):
        """Генерация тестового тепловизорного изображения"""
        # Создаем тепловую карту 640x512 (размер из документации)
        height, width = 512, 640
        
        # Базовая температура
        base_temp = 25.0
        
        # Создаем тепловую карту с некоторыми горячими зонами
        thermal_map = np.ones((height, width), dtype=np.float32) * base_temp
        
        # Добавляем "горячие" зоны
        for i in range(3):
            center_x = np.random.randint(100, width-100)
            center_y = np.random.randint(100, height-100)
            radius = np.random.randint(30, 80)
            temp = np.random.uniform(30.0, 80.0)
            
            # Создаем круглую горячую зону
            y, x = np.ogrid[:height, :width]
            mask = (x - center_x)**2 + (y - center_y)**2 <= radius**2
            thermal_map[mask] = temp
        
        # Нормализуем для отображения
        thermal_normalized = cv2.normalize(thermal_map, None, 0, 255, cv2.NORM_MINMAX)
        thermal_normalized = thermal_normalized.astype(np.uint8)
        
        # Применяем цветовую карту
        thermal_colored = cv2.applyColorMap(thermal_normalized, cv2.COLORMAP_JET)
        
        return thermal_colored, thermal_map
    
    def process_zone(self, zone, thermal_map):
        """Обработка конкретной зоны"""
        try:
            # Извлекаем область зоны из тепловой карты
            zone_area = thermal_map[zone.y:zone.y+zone.height, zone.x:zone.x+zone.width]
            
            # Рассчитываем максимальную температуру в зоне
            max_temp = np.max(zone_area)
            
            # Корректировка с учетом коэффициента излучения
            corrected_temp = max_temp * float(zone.emissivity)
            
            # Определяем статус
            status = 'normal'
            if corrected_temp >= zone.alarm_temp:
                status = 'alarm'
                self.trigger_alarm(zone, corrected_temp, 'alarm')
            elif corrected_temp >= zone.warning_temp:
                status = 'warning'
                self.trigger_alarm(zone, corrected_temp, 'warning')
            
            # Сохраняем измерение в базу
            with self.app.app_context():
                measurement = TemperatureMeasurement(
                    zone_id=zone.id,
                    temperature=corrected_temp,
                    status=status
                )
                db.session.add(measurement)
                db.session.commit()
            
            return {
                'zone_id': zone.id,
                'temperature': float(corrected_temp),
                'status': status,
                'x': zone.x,
                'y': zone.y,
                'width': zone.width,
                'height': zone.height,
                'name': zone.name
            }
            
        except Exception as e:
            print(f"Ошибка обработки зоны {zone.name}: {e}")
            return None
    
    def trigger_alarm(self, zone, temperature, alarm_type):
        """Активация тревоги"""
        try:
            # Проверяем, не было ли недавно уже такой тревоги
            zone_key = f"{zone.id}_{alarm_type}"
            last_check = self.last_alarm_check.get(zone_key, 0)
            
            if time.time() - last_check < Config.ALARM_CHECK_INTERVAL:
                return
            
            self.last_alarm_check[zone_key] = time.time()
            
            with self.app.app_context():
                # Создаем запись о тревоге
                threshold = zone.alarm_temp if alarm_type == 'alarm' else zone.warning_temp
                message = f"{'АВАРИЯ' if alarm_type == 'alarm' else 'Предупреждение'}: " \
                         f"{zone.name} - {temperature:.1f}°C (порог: {threshold}°C)"
                
                alarm = Alarm(
                    zone_id=zone.id,
                    alarm_type=alarm_type,
                    temperature=temperature,
                    threshold=threshold,
                    message=message,
                    acknowledged=False
                )
                
                db.session.add(alarm)
                db.session.commit()
                
                # Создаем снимок
                self.capture_snapshot(zone.id, temperature)
                
                print(f"ТРЕВОГА: {message}")
                
        except Exception as e:
            print(f"Ошибка создания тревоги: {e}")
    
    def capture_snapshot(self, zone_id, temperature):
        """Создание снимка зоны"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"zone_{zone_id}_{timestamp}.jpg"
            filepath = os.path.join(Config.SNAPSHOTS_DIR, filename)
            
            # Генерируем и сохраняем изображение
            thermal_colored, _ = self.generate_thermal_image()
            cv2.imwrite(filepath, thermal_colored)
            
            with self.app.app_context():
                snapshot = Snapshot(
                    zone_id=zone_id,
                    image_path=filepath,
                    temperature=temperature
                )
                db.session.add(snapshot)
                db.session.commit()
                
        except Exception as e:
            print(f"Ошибка создания снимка: {e}")
    
    def start_processing(self):
        """Запуск обработки температурных данных"""
        if not self.connect_camera():
            print("Не удалось подключиться к камере")
            return
        
        self.is_processing = True
        
        def process_loop():
            while self.is_processing:
                try:
                    # Получаем тепловое изображение
                    thermal_colored, thermal_map = self.generate_thermal_image()
                    
                    # Получаем все зоны из базы
                    with self.app.app_context():
                        zones = ThermalZone.query.all()
                    
                    # Обрабатываем каждую зону
                    zone_results = []
                    for zone in zones:
                        result = self.process_zone(zone, thermal_map)
                        if result:
                            zone_results.append(result)
                    
                    # Здесь можно отправить результаты через WebSocket
                    # или обновить OPC UA переменные
                    
                    # Ждем перед следующим измерением
                    time.sleep(Config.MEASUREMENT_INTERVAL)
                    
                except Exception as e:
                    print(f"Ошибка в цикле обработки: {e}")
                    time.sleep(5)
        
        # Запускаем обработку в отдельном потоке
        processing_thread = threading.Thread(target=process_loop, daemon=True)
        processing_thread.start()
        
        print("Обработка тепловизионных данных запущена")
    
    def stop_processing(self):
        """Остановка обработки"""
        self.is_processing = False
        print("Обработка тепловизионных данных остановлена")