# models.py
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


class Material(db.Model):
    __tablename__ = 'material'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50), nullable=True)
    adhesion = db.Column(db.Float, nullable=True)  # 新增：粘性
    thickness = db.Column(db.Float, nullable=True)
    width = db.Column(db.Float, nullable=True)
    length = db.Column(db.Float, nullable=True)
    unit = db.Column(db.String(20), default="件")
    safe_stock = db.Column(db.Integer, default=0)
    location = db.Column(db.String(50), nullable=True)

    __table_args__ = (
        db.Index('idx_material_code', 'code'),
        db.Index('idx_material_name', 'name'),
    )


class Stock(db.Model):
    __tablename__ = 'stock'
    
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey('material.id'), nullable=False, unique=True)
    quantity = db.Column(db.Integer, default=0, nullable=False)

    material = db.relationship('Material', backref=db.backref('current_stock', uselist=False))


class InboundRecord(db.Model):
    __tablename__ = 'inbound_record'
    
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey('material.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.now)

    material = db.relationship('Material', backref=db.backref('inbound_records', lazy='dynamic'))

    __table_args__ = (
        db.Index('idx_inbound_material_time', 'material_id', 'timestamp'),
    )


class OutboundRecord(db.Model):
    __tablename__ = 'outbound_record'
    
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey('material.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.now)

    material = db.relationship('Material', backref=db.backref('outbound_records', lazy='dynamic'))

    __table_args__ = (
        db.Index('idx_outbound_material_time', 'material_id', 'timestamp'),
    )