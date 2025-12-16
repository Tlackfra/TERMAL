from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects.postgresql import JSONB, INET

db = SQLAlchemy()

class ThermalZone(db.Model):
    __tablename__ = 'thermal_zones'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    x = db.Column(db.Integer)
    y = db.Column(db.Integer)
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    warning_temp = db.Column(db.Numeric(5,2), default=50.0)
    alarm_temp = db.Column(db.Numeric(5,2), default=70.0)
    emissivity = db.Column(db.Numeric(3,2), default=0.95)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    measurements = db.relationship('TemperatureMeasurement', backref='zone', lazy=True)
    alarms = db.relationship('Alarm', backref='zone', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'x': self.x,
            'y': self.y,
            'width': self.width,
            'height': self.height,
            'warning_temp': float(self.warning_temp),
            'alarm_temp': float(self.alarm_temp),
            'emissivity': float(self.emissivity),
            'status': self.get_status()
        }
    
    def get_status(self):
        # Получаем последнее измерение
        last_measurement = TemperatureMeasurement.query.filter_by(
            zone_id=self.id
        ).order_by(TemperatureMeasurement.measurement_time.desc()).first()
        
        if not last_measurement:
            return 'unknown'
        
        return last_measurement.status

class TemperatureMeasurement(db.Model):
    __tablename__ = 'temperature_measurements'
    
    id = db.Column(db.Integer, primary_key=True)
    zone_id = db.Column(db.Integer, db.ForeignKey('thermal_zones.id'))
    temperature = db.Column(db.Numeric(5,2))
    measurement_time = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20))
    
    def to_dict(self):
        return {
            'id': self.id,
            'zone_id': self.zone_id,
            'temperature': float(self.temperature),
            'measurement_time': self.measurement_time.isoformat(),
            'status': self.status
        }

class Alarm(db.Model):
    __tablename__ = 'alarms'
    
    id = db.Column(db.Integer, primary_key=True)
    zone_id = db.Column(db.Integer, db.ForeignKey('thermal_zones.id'))
    alarm_type = db.Column(db.String(20))
    temperature = db.Column(db.Numeric(5,2))
    threshold = db.Column(db.Numeric(5,2))
    message = db.Column(db.Text)
    acknowledged = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    acknowledged_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'zone_id': self.zone_id,
            'zone_name': self.zone.name if self.zone else 'Unknown',
            'alarm_type': self.alarm_type,
            'temperature': float(self.temperature),
            'threshold': float(self.threshold),
            'message': self.message,
            'acknowledged': self.acknowledged,
            'created_at': self.created_at.isoformat(),
            'acknowledged_at': self.acknowledged_at.isoformat() if self.acknowledged_at else None
        }

class SystemSetting(db.Model):
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True)
    value = db.Column(db.Text)
    description = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Snapshot(db.Model):
    __tablename__ = 'snapshots'
    
    id = db.Column(db.Integer, primary_key=True)
    zone_id = db.Column(db.Integer, db.ForeignKey('thermal_zones.id'))
    image_path = db.Column(db.Text)
    temperature = db.Column(db.Numeric(5,2))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    action = db.Column(db.String(100))
    details = db.Column(JSONB)
    ip_address = db.Column(INET)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)