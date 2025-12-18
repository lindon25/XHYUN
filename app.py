import os
import sys
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash
from models import db, Material, Stock, InboundRecord, OutboundRecord
from sqlalchemy.orm import joinedload
from datetime import datetime

# ========================
# 路径工具函数（兼容 PyInstaller）
# ========================
def resource_path(relative_path):
    """获取资源绝对路径（兼容开发和打包环境）"""
    try:
        # PyInstaller 创建临时文件夹 _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def get_data_dir():
    """获取应用数据目录（数据库持久化存储）"""
    if getattr(sys, 'frozen', False):
        # 打包后的 .exe（Windows）
        return Path.home() / "AppData" / "Local" / "InventoryApp"
        # macOS: Path.home() / "Library" / "Application Support" / "InventoryApp"
        # Linux: Path.home() / ".local" / "share" / "inventory-app"
    else:
        # 开发模式
        return Path(os.path.abspath(os.path.dirname(__file__))) / "instance"

# ========================
# 创建 Flask 应用
# ========================
app = Flask(
    __name__,
    template_folder=resource_path('templates'),
    static_folder=resource_path('static')  # 如果没有 static 文件夹，可注释此行
)
app.config['SECRET_KEY'] = 'xhyun-secret-key-2025'

# 确保数据目录存在
data_dir = get_data_dir()
data_dir.mkdir(parents=True, exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{data_dir / "inventory.db"}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
_initialized = False


def to_float(val):
    """安全转换字符串为 float，空值或无效值返回 None"""
    if not val or not str(val).strip():
        return None
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return None


@app.before_request
def init_db_once():
    global _initialized
    if not _initialized:
        with app.app_context():
            db.create_all()
            if Material.query.count() == 0:
                m1 = Material(
                    code='R001',
                    name='PI2550',
                    type='原料',
                    adhesion=3.2,
                    thickness=12.5,
                    width=500.0,
                    length=100.0,
                    unit='卷',
                    safe_stock=100,
                    location='A-01'
                )
                m2 = Material(
                    code='C001',
                    name='PET胶带',
                    type='辅料',
                    adhesion=1.8,
                    thickness=50.0,
                    width=1000.0,
                    length=50.0,
                    unit='卷',
                    safe_stock=100,
                    location='B-02'
                )
                db.session.add_all([m1, m2])
                db.session.commit()

                s1 = Stock(material_id=m1.id, quantity=80)
                s2 = Stock(material_id=m2.id, quantity=60)
                db.session.add_all([s1, s2])
                db.session.commit()
        _initialized = True


# ========================
# 主要业务路由（保持不变）
# ========================

@app.route('/')
def index():
    stocks = Stock.query.join(Material).all()
    low_stock_items = [s for s in stocks if s.quantity < s.material.safe_stock]
    return render_template('index.html', stocks=stocks, low_stock_items=low_stock_items)


@app.route('/add_material', methods=['GET', 'POST'])
def add_material():
    if request.method == 'POST':
        code = request.form.get('code', '').strip()
        name = request.form.get('name', '').strip()
        type_ = request.form.get('type', '').strip()
        unit = request.form.get('unit', '件').strip()
        safe_stock_str = request.form.get('safe_stock', '0').strip()
        location = request.form.get('location', '').strip() or None

        try:
            safe_stock = int(safe_stock_str) if safe_stock_str else 0
        except ValueError:
            safe_stock = 0

        adhesion = to_float(request.form.get('adhesion'))
        thickness = to_float(request.form.get('thickness'))
        width = to_float(request.form.get('width'))
        length = to_float(request.form.get('length'))

        if not code or not name:
            flash('物料编码和品名不能为空！', 'danger')
            return render_template('add_material.html')

        if Material.query.filter_by(code=code).first():
            flash(f'物料编码 {code} 已存在！', 'danger')
            return render_template('add_material.html')

        try:
            mat = Material(
                code=code,
                name=name,
                type=type_,
                adhesion=adhesion,
                thickness=thickness,
                width=width,
                length=length,
                unit=unit,
                safe_stock=safe_stock,
                location=location
            )
            db.session.add(mat)
            db.session.flush()

            stock = Stock(material_id=mat.id, quantity=0)
            db.session.add(stock)
            db.session.commit()

            flash('物料添加成功！', 'success')
            return redirect(url_for('index'))

        except Exception as e:
            db.session.rollback()
            print("❌ 添加物料失败:", repr(e))
            flash('保存失败，请检查输入格式！', 'danger')
            return render_template('add_material.html')

    return render_template('add_material.html')


@app.route('/inbound', methods=['GET', 'POST'])
def inbound():
    if request.method == 'POST':
        try:
            timestamp_str = request.form.get('timestamp', '').strip()
            if timestamp_str:
                inbound_time = datetime.strptime(timestamp_str, '%Y-%m-%dT%H:%M')
            else:
                inbound_time = datetime.now()

            code = request.form.get('material_code', '').strip()
            name = request.form.get('material_name', '').strip()
            type_ = request.form.get('material_type', '').strip() or None
            unit = request.form.get('unit', '').strip() or '件'
            location = request.form.get('location', '').strip() or None

            adhesion = to_float(request.form.get('adhesion'))
            thickness = to_float(request.form.get('thickness'))
            width = to_float(request.form.get('width'))
            length = to_float(request.form.get('length'))

            safe_stock_str = request.form.get('safe_stock', '0').strip()
            try:
                safe_stock = int(safe_stock_str) if safe_stock_str else 0
                if safe_stock < 0:
                    safe_stock = 0
            except ValueError:
                safe_stock = 0

            qty_str = request.form.get('quantity', '').strip()
            if not qty_str:
                flash('请输入入库数量！', 'danger')
                return redirect(url_for('inbound'))
            qty = int(qty_str)
            if qty <= 0:
                flash('入库数量必须大于0！', 'danger')
                return redirect(url_for('inbound'))

            if not code:
                flash('物料编码不能为空！', 'danger')
                return redirect(url_for('inbound'))
            if not name:
                flash('物料名称不能为空！', 'danger')
                return redirect(url_for('inbound'))

            material = Material.query.filter_by(code=code).first()
            if not material:
                material = Material(
                    code=code,
                    name=name,
                    type=type_,
                    adhesion=adhesion,
                    thickness=thickness,
                    width=width,
                    length=length,
                    unit=unit,
                    safe_stock=safe_stock,
                    location=location
                )
                db.session.add(material)
                db.session.flush()

                stock = Stock(material_id=material.id, quantity=0)
                db.session.add(stock)
            else:
                stock = Stock.query.filter_by(material_id=material.id).first()
                if not stock:
                    stock = Stock(material_id=material.id, quantity=0)
                    db.session.add(stock)

            stock.quantity += qty

            record = InboundRecord(
                material_id=material.id,
                quantity=qty,
                timestamp=inbound_time
            )
            db.session.add(record)

            db.session.commit()
            flash(f'✅ 物料 {code} 成功入库 {qty} {unit}！', 'success')
            return redirect(url_for('inbound'))

        except ValueError as e:
            db.session.rollback()
            flash('数量或日期格式错误，请检查输入！', 'danger')
            return redirect(url_for('inbound'))
        except Exception as e:
            db.session.rollback()
            print("入库异常:", repr(e))
            flash('入库失败，请重试！', 'danger')
            return redirect(url_for('inbound'))

    records = InboundRecord.query.join(Material).order_by(InboundRecord.timestamp.desc()).limit(100).all()
    now = datetime.now().strftime('%Y-%m-%dT%H:%M')
    return render_template('inbound.html', inbound_records=records, now=now)


@app.route('/outbound', methods=['GET', 'POST'])
def outbound():
    materials = Material.query.all()

    if request.method == 'POST':
        try:
            material_id = int(request.form['material_id'])
            qty = int(request.form['quantity'])
            timestamp_str = request.form.get('timestamp')
            if timestamp_str:
                outbound_time = datetime.strptime(timestamp_str, '%Y-%m-%dT%H:%M')
            else:
                outbound_time = datetime.now()
        except (ValueError, TypeError):
            flash('请输入有效的数量和日期时间！', 'danger')
            records = OutboundRecord.query.join(Material).order_by(OutboundRecord.timestamp.desc()).limit(100).all()
            now = datetime.now().strftime('%Y-%m-%dT%H:%M')
            return render_template('outbound.html', materials=materials, outbound_records=records, now=now)

        material = Material.query.get(material_id)
        stock = Stock.query.filter_by(material_id=material_id).first()

        if not material or not stock:
            flash('物料不存在！', 'danger')
            records = OutboundRecord.query.join(Material).order_by(OutboundRecord.timestamp.desc()).limit(100).all()
            now = datetime.now().strftime('%Y-%m-%dT%H:%M')
            return render_template('outbound.html', materials=materials, outbound_records=records, now=now)

        if stock.quantity < qty:
            flash(f'库存不足！当前仅剩 {stock.quantity} {material.unit}', 'danger')
            records = OutboundRecord.query.join(Material).order_by(OutboundRecord.timestamp.desc()).limit(100).all()
            now = datetime.now().strftime('%Y-%m-%dT%H:%M')
            return render_template('outbound.html', materials=materials, outbound_records=records, now=now)

        stock.quantity -= qty

        record = OutboundRecord(
            material_id=material_id,
            quantity=qty,
            timestamp=outbound_time
        )
        db.session.add(record)

        try:
            db.session.commit()
            flash(f'✅ 出库成功！减少 {qty} {material.unit}', 'success')
            return redirect(url_for('outbound'))
        except Exception as e:
            db.session.rollback()
            print("出库异常:", repr(e))
            flash('出库操作失败，请重试！', 'danger')
            records = OutboundRecord.query.join(Material).order_by(OutboundRecord.timestamp.desc()).limit(100).all()
            now = datetime.now().strftime('%Y-%m-%dT%H:%M')
            return render_template('outbound.html', materials=materials, outbound_records=records, now=now)

    records = OutboundRecord.query.join(Material).order_by(OutboundRecord.timestamp.desc()).limit(100).all()
    now = datetime.now().strftime('%Y-%m-%dT%H:%M')
    return render_template('outbound.html', materials=materials, outbound_records=records, now=now)


@app.route('/search')
def search():
    query = request.args.get('q', '').strip()
    results = []
    if query:
        results = Stock.query.join(Material).filter(
            (Material.code.contains(query)) |
            (Material.name.contains(query)) |
            (Material.type.contains(query))
        ).all()
    return render_template('search.html', query=query, results=results)


@app.route('/stock_data')
def stock_data():
    materials = Material.query.options(joinedload(Material.current_stock)).all()
    return render_template('stock_data.html', materials=materials)


@app.route('/overview')
def overview():
    return render_template('placeholder.html', title='数据综述')


@app.route('/personnel')
def personnel():
    return render_template('placeholder.html', title='人员信息')


@app.route('/order')
def order():
    return render_template('placeholder.html', title='订单信息')


@app.route('/production')
def production():
    return render_template('placeholder.html', title='生产信息')


@app.route('/equipment')
def equipment():
    return render_template('placeholder.html', title='设备信息')


# ========================
# 启动应用（关闭 debug！）
# ========================
if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5001, debug=False)