'''
业务逻辑层 - 天气获取、到期检测、邮件提醒、数据导出
'''

import os
import sys
import json
import smtplib
import subprocess
import urllib.request
import urllib.parse
import re
import time
import csv
from datetime import (datetime, date, timedelta)
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import hcb_db
if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
OPEN_METEO_WEATHER_URL = 'https://api.open-meteo.com/v1/forecast'
OPEN_METEO_GEO_URL = 'https://geocoding-api.open-meteo.com/v1/search'
WEATHER_CN_URL = 'http://www.weather.com.cn/weather/{code}.shtml'
BIAOYANG_DAYS = 28
TONGYANG_MAX_TEMP = 600
TONGYANG_MAX_DAYS = 60
TONG_START_SAME_DAY = '当天'
TONG_START_NEXT_DAY = '次日'
THEME_DARK = '深色'
THEME_LIGHT = '浅色'
ADVANCE_DAYS = 3
CITY_COORDS = {'北京': (39.9, 116.41), '上海': (31.23, 121.47), '天津': (39.13, 117.2), '重庆': (29.56, 106.55), '石家庄': (38.04, 114.51), '唐山': (39.63, 118.18), '秦皇岛': (39.93, 119.6), '邯郸': (36.61, 114.49), '邢台': (37.07, 114.5), '保定': (38.87, 115.46), '张家口': (40.77, 114.89), '承德': (40.95, 117.93), '沧州': (38.3, 116.84), '廊坊': (39.54, 116.68), '衡水': (37.74, 115.69), '太原': (37.87, 112.55), '大同': (40.08, 113.3), '阳泉': (37.86, 113.58), '长治': (36.2, 113.12), '晋城': (35.49, 112.85), '朔州': (39.33, 112.43), '晋中': (37.69, 112.74), '运城': (35.03, 111.01), '忻州': (38.42, 112.73), '临汾': (36.09, 111.52), '吕梁': (37.52, 111.13), '呼和浩特': (40.84, 111.75), '包头': (40.66, 109.83), '乌海': (39.66, 106.8), '赤峰': (42.26, 118.89), '通辽': (43.65, 122.24), '鄂尔多斯': (39.61, 109.78), '呼伦贝尔': (49.21, 119.77), '沈阳': (41.8, 123.43), '大连': (38.91, 121.62), '鞍山': (41.11, 123.0), '抚顺': (41.88, 123.92), '本溪': (41.3, 123.77), '丹东': (40.0, 124.35), '锦州': (41.1, 121.13), '长春': (43.82, 125.32), '吉林': (43.84, 126.55), '四平': (43.17, 124.37), '通化': (41.73, 125.94), '白山': (41.94, 126.42), '松原': (45.11, 124.82), '白城': (45.62, 122.84), '哈尔滨': (45.8, 126.53), '齐齐哈尔': (47.35, 123.92), '鸡西': (45.3, 130.97), '鹤岗': (47.35, 130.28), '双鸭山': (46.65, 131.16), '大庆': (46.59, 125.1), '伊春': (47.73, 128.84), '佳木斯': (46.8, 130.32), '七台河': (45.78, 130.85), '牡丹江': (44.58, 129.6), '黑河': (50.25, 127.5), '绥化': (46.64, 126.99), '南京': (32.06, 118.78), '苏州': (31.3, 120.59), '无锡': (31.57, 120.3), '徐州': (34.26, 117.28), '常州': (31.78, 119.95), '南通': (32.01, 120.86), '连云港': (34.6, 119.18), '淮安': (33.61, 119.02), '盐城': (33.38, 120.12), '扬州': (32.4, 119.42), '镇江': (32.2, 119.43), '泰州': (32.46, 119.92), '宿迁': (33.96, 118.28), '杭州': (30.27, 120.15), '宁波': (29.87, 121.55), '温州': (28.0, 120.7), '嘉兴': (30.75, 120.76), '湖州': (30.86, 120.1), '绍兴': (30.0, 120.58), '金华': (29.08, 119.65), '衢州': (28.97, 118.87), '舟山': (30.0, 122.1), '台州': (28.66, 121.42), '丽水': (28.45, 119.92), '合肥': (31.87, 117.28), '芜湖': (31.33, 118.37), '蚌埠': (32.92, 117.38), '淮南': (32.63, 117.0), '马鞍山': (31.68, 118.51), '淮北': (33.95, 116.8), '铜陵': (30.93, 117.81), '安庆': (30.53, 117.05), '黄山': (29.71, 118.32), '滁州': (32.3, 118.32), '阜阳': (32.9, 115.82), '宿州': (33.64, 116.98), '六安': (31.73, 116.52), '亳州': (33.86, 115.78), '池州': (30.65, 117.48), '宣城': (30.95, 118.76), '福州': (26.08, 119.3), '厦门': (24.48, 118.09), '莆田': (25.43, 119.01), '三明': (26.27, 117.64), '泉州': (24.91, 118.68), '漳州': (24.51, 117.65), '南平': (27.29, 118.17), '龙岩': (25.08, 117.03), '宁德': (26.67, 119.55), '南昌': (28.68, 115.88), '景德镇': (29.27, 117.21), '萍乡': (27.63, 113.85), '九江': (29.7, 116.0), '新余': (27.82, 114.93), '鹰潭': (28.26, 117.07), '赣州': (25.83, 114.93), '吉安': (27.12, 114.99), '宜春': (27.8, 114.42), '抚州': (27.95, 116.36), '上饶': (28.45, 117.97), '济南': (36.65, 117.12), '青岛': (36.07, 120.38), '淄博': (36.81, 118.06), '枣庄': (34.81, 117.32), '东营': (37.43, 118.67), '烟台': (37.46, 121.45), '潍坊': (36.71, 119.16), '济宁': (35.42, 116.4), '泰安': (36.2, 117.09), '威海': (37.5, 122.12), '日照': (35.43, 119.53), '莱芜': (36.2, 117.66), '临沂': (35.05, 118.35), '德州': (37.45, 116.36), '聊城': (36.46, 115.98), '滨州': (37.38, 117.97), '菏泽': (35.24, 115.48), '郑州': (34.75, 113.63), '开封': (34.8, 114.3), '洛阳': (34.62, 112.45), '平顶山': (33.77, 113.19), '安阳': (36.1, 114.39), '鹤壁': (35.75, 114.17), '新乡': (35.31, 113.88), '焦作': (35.24, 113.24), '濮阳': (35.77, 115.03), '许昌': (34.02, 113.85), '漯河': (33.58, 114.02), '三门峡': (34.77, 111.4), '南阳': (33.0, 112.53), '商丘': (34.45, 115.65), '信阳': (32.15, 114.07), '周口': (33.63, 114.65), '驻马店': (32.98, 114.02), '济源': (35.07, 112.6), '武汉': (30.59, 114.31), '黄石': (30.2, 115.03), '十堰': (32.63, 110.8), '宜昌': (30.7, 111.28), '襄阳': (32.01, 112.12), '鄂州': (30.4, 114.89), '荆门': (31.04, 112.2), '孝感': (30.93, 113.92), '荆州': (30.33, 112.24), '黄冈': (30.45, 114.87), '咸宁': (29.83, 114.32), '随州': (31.72, 113.37), '恩施': (30.28, 109.48), '长沙': (28.23, 112.98), '株洲': (27.83, 113.15), '湘潭': (27.83, 112.95), '衡阳': (26.9, 112.57), '邵阳': (27.24, 111.47), '岳阳': (29.37, 113.13), '常德': (29.03, 111.7), '张家界': (29.12, 110.48), '益阳': (28.6, 112.33), '郴州': (25.78, 113.02), '永州': (26.46, 111.6), '怀化': (27.57, 109.98), '娄底': (27.73, 112.0), '湘西': (28.31, 109.74), '广州': (23.13, 113.26), '韶关': (24.81, 113.6), '深圳': (22.54, 114.06), '珠海': (22.27, 113.57), '汕头': (23.35, 116.68), '佛山': (23.03, 113.12), '江门': (22.58, 113.08), '湛江': (21.27, 110.36), '茂名': (21.66, 110.93), '肇庆': (23.05, 112.47), '惠州': (23.11, 114.42), '梅州': (24.29, 116.12), '汕尾': (22.79, 115.37), '河源': (23.74, 114.7), '阳江': (21.86, 111.98), '清远': (23.68, 113.06), '东莞': (23.05, 113.75), '中山': (22.52, 113.39), '潮州': (23.66, 116.63), '揭阳': (23.55, 116.35), '云浮': (22.92, 112.04), '南宁': (22.82, 108.32), '柳州': (24.33, 109.43), '桂林': (25.28, 110.28), '梧州': (23.48, 111.32), '北海': (21.48, 109.1), '防城港': (21.67, 108.35), '钦州': (21.95, 108.62), '贵港': (23.09, 109.6), '玉林': (22.63, 110.15), '百色': (23.9, 106.62), '贺州': (24.41, 111.55), '河池': (24.69, 108.04), '来宾': (23.74, 109.22), '崇左': (22.4, 107.37), '海口': (20.02, 110.35), '三亚': (18.25, 109.51), '三沙': (16.83, 112.33), '儋州': (19.52, 109.58), '成都': (30.67, 104.07), '自贡': (29.35, 104.78), '攀枝花': (26.58, 101.72), '泸州': (28.87, 105.44), '德阳': (31.13, 104.4), '绵阳': (31.47, 104.68), '广元': (32.44, 105.84), '遂宁': (30.5, 105.59), '内江': (29.58, 105.06), '乐山': (29.58, 103.77), '南充': (30.8, 106.09), '眉山': (30.08, 103.85), '宜宾': (28.76, 104.64), '广安': (30.46, 106.63), '达州': (31.21, 107.47), '雅安': (30.01, 103.0), '巴中': (31.87, 106.75), '资阳': (30.12, 104.65), '阿坝': (31.9, 102.22), '甘孜': (30.05, 101.96), '凉山': (27.88, 102.27), '贵阳': (26.65, 106.63), '六盘水': (26.59, 104.83), '遵义': (27.73, 106.93), '安顺': (26.25, 105.95), '毕节': (27.3, 105.28), '铜仁': (27.72, 109.19), '黔西南': (25.09, 104.9), '黔东南': (26.58, 107.98), '黔南': (26.26, 107.51), '昆明': (25.04, 102.71), '曲靖': (25.49, 103.8), '玉溪': (24.35, 102.55), '保山': (25.12, 99.17), '昭通': (27.34, 103.72), '丽江': (26.88, 100.23), '普洱': (22.79, 100.97), '临沧': (23.88, 100.09), '楚雄': (25.04, 101.55), '红河': (23.37, 103.4), '文山': (23.4, 104.25), '西双版纳': (22.01, 100.8), '大理': (25.61, 100.23), '德宏': (24.43, 98.58), '怒江': (25.85, 98.86), '迪庆': (27.83, 99.71), '拉萨': (29.65, 91.13), '日喀则': (29.27, 88.88), '昌都': (31.14, 97.18), '林芝': (29.65, 94.36), '山南': (29.24, 91.77), '那曲': (31.48, 92.05), '阿里': (32.5, 80.1), '西安': (34.34, 108.94), '铜川': (35.08, 109.12), '宝鸡': (34.36, 107.24), '咸阳': (34.33, 108.71), '渭南': (34.5, 109.51), '延安': (36.59, 109.49), '汉中': (33.08, 107.03), '榆林': (38.29, 109.74), '安康': (32.69, 109.03), '商洛': (33.87, 109.94), '兰州': (36.06, 103.83), '嘉峪关': (39.77, 98.29), '金昌': (38.52, 102.19), '白银': (36.55, 104.14), '天水': (34.58, 105.72), '武威': (37.93, 102.64), '张掖': (38.93, 100.45), '平凉': (35.54, 106.68), '酒泉': (39.74, 98.49), '庆阳': (35.73, 107.64), '定西': (35.58, 104.63), '陇南': (33.4, 104.92), '临夏': (35.6, 103.21), '甘南': (34.98, 102.91), '西宁': (36.62, 101.78), '海东': (36.5, 102.1), '海北': (36.96, 100.9), '黄南': (35.52, 102.02), '海南': (36.28, 100.62), '果洛': (34.47, 100.24), '玉树': (33.01, 97.01), '海西': (37.29, 97.37), '银川': (38.49, 106.23), '石嘴山': (39.04, 106.39), '吴忠': (37.98, 106.2), '固原': (36.0, 106.28), '中卫': (37.52, 105.19), '乌鲁木齐': (43.83, 87.62), '克拉玛依': (45.58, 84.87), '吐鲁番': (42.95, 89.19), '哈密': (42.82, 93.52), '昌吉': (44.01, 87.3), '博尔塔拉': (44.9, 82.07), '巴音郭楞': (41.73, 86.18), '阿克苏': (41.17, 80.26), '克孜勒苏': (39.72, 76.17), '喀什': (39.47, 75.99), '和田': (37.11, 79.92), '伊犁': (43.92, 81.32), '塔城': (46.75, 82.99), '阿勒泰': (47.85, 88.14), '石河子': (44.31, 86.08), '香港': (22.32, 114.17), '澳门': (22.2, 113.55), '台北': (25.03, 121.56), '高雄': (22.62, 120.31), '台中': (24.15, 120.68), '台南': (22.99, 120.21)}

def _as_flag(value, default=False):
    '''把配置里的开关值统一转成 bool（兼容 1/0、是/否、√/空 等写法）'''

    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip() in ('1', '是', 'True', 'true', '√', '开启', 'on')

def read_ini():
    '''读取Temp.ini配置'''

    ini_path = os.path.join(APP_DIR, 'Temp.ini')
    if not os.path.exists(ini_path):
        return {'地区': '北京', '文件名': '新建数据库.dat', '查询天数': 1, '界面主题': THEME_DARK}
    with open(ini_path, 'r', encoding='gbk') as f:
        content = f.read()
    import configparser
    cp = configparser.ConfigParser(strict=False)
    try:
        cp.read_string(content)
    except Exception:
        return {'地区': '北京', '文件名': '新建数据库.dat', '查询天数': 1, '界面主题': THEME_DARK}
    result = {}
    try:
        result['地区'] = cp.get('天气配置', '地区')
    except Exception:
        result['地区'] = '北京'
    try:
        result['文件名'] = cp.get('数据库文件名', '文件名')
    except Exception:
        result['文件名'] = '新建数据库.dat'
    try:
        result['查询天数'] = cp.getint('查询几天内到期试块', '数值')
    except Exception:
        result['查询天数'] = 1
    try:
        result['自动记录温度'] = _as_flag(cp.get('系统设置', '自动记录温度'), True)
    except Exception:
        result['自动记录温度'] = True
    try:
        result['邮件提醒'] = _as_flag(cp.get('系统设置', '邮件提醒'), False)
    except Exception:
        result['邮件提醒'] = False
    try:
        _mode = str(cp.get('同养记录设置', '开始计算温度') or '').strip()
    except Exception:
        _mode = ''
    result['同养开始'] = TONG_START_NEXT_DAY if _mode == TONG_START_NEXT_DAY else TONG_START_SAME_DAY
    try:
        _theme = str(cp.get('系统设置', '界面主题') or '').strip()
    except Exception:
        _theme = ''
    result['界面主题'] = THEME_LIGHT if _theme == THEME_LIGHT else THEME_DARK
    return result

def get_db_path(config):
    '''从配置解析数据库路径，自动检测实际位置'''

    db_file = config.get('文件名', '新建数据库.dat')
    if os.path.isabs(db_file):
        if os.path.exists(db_file):
            return db_file
        local = os.path.join(APP_DIR, os.path.basename(db_file))
        if os.path.exists(local):
            return local
    local = os.path.join(APP_DIR, os.path.basename(db_file))
    if os.path.exists(local):
        return local
    if os.path.isabs(db_file):
        return db_file
    return os.path.join(APP_DIR, db_file)

def save_ini(config):
    '''保存配置到Temp.ini'''

    import configparser
    ini_path = os.path.join(APP_DIR, 'Temp.ini')
    cp = configparser.ConfigParser()
    if os.path.exists(ini_path):
        with open(ini_path, 'r', encoding='gbk') as f:
            cp.read_string(f.read())
    for section in ('天气配置', '数据库文件名', '查询几天内到期试块', '邮件提醒', '系统设置', '同养记录设置'):
        if cp.has_section(section):
            continue
        cp.add_section(section)
    cp.set('天气配置', '地区', config.get('地区', '北京'))
    cp.set('数据库文件名', '文件名', config.get('文件名', '新建数据库.dat'))
    cp.set('查询几天内到期试块', '数值', str(config.get('查询天数', 1)))
    cp.set('系统设置', '自动记录温度', '1' if _as_flag(config.get('自动记录温度'), True) else '0')
    cp.set('系统设置', '邮件提醒', '1' if _as_flag(config.get('邮件提醒'), False) else '0')
    cp.set('同养记录设置', '开始计算温度', TONG_START_NEXT_DAY if config.get('同养开始') == TONG_START_NEXT_DAY else TONG_START_SAME_DAY)
    cp.set('系统设置', '界面主题', THEME_LIGHT if config.get('界面主题') == THEME_LIGHT else THEME_DARK)
    with open(ini_path, 'w', encoding='gbk') as f:
        cp.write(f)

def get_city_code(city_name):
    '''从cssj.mdb城市编码表查找城市编码'''

    mdb_path = os.path.join(APP_DIR, 'cssj.mdb')
    if not os.path.exists(mdb_path):
        return
    try:
        from access_parser import AccessParser
        db = AccessParser(mdb_path)
        table = db.get_table('csbm')
        if table is None:
            return
        table.parse()
        cities = table.parsed_table
        if cities is None:
            return
        names = cities.get('城市名称', [])
        codes = cities.get('城市编码', [])
        for i in range(len(names)):
            if not names[i]:
                continue
            if city_name in str(names[i]):
                return codes[i]
        return
    except Exception:
        return

def get_weather_openmeteo(city_name):
    '''Open-Meteo API获取天气，返回(max,min,avg)或None'''

    try:
        lat, lon = None, None
        if city_name in CITY_COORDS:
            lat, lon = CITY_COORDS[city_name]
        else:
            geo_url = f'{OPEN_METEO_GEO_URL}?name={urllib.parse.quote(city_name)}&count=10&language=zh'
            req = urllib.request.Request(geo_url, headers={'User-Agent': 'Mozilla/5.0'})
            resp = urllib.request.urlopen(req, timeout=10)
            geo_data = json.loads(resp.read())
            if 'results' not in geo_data or not geo_data['results']:
                return
            best = None
            for r in geo_data['results']:
                if r.get('country_code') == 'CN':
                    pop = r.get('population', 0)
                    if best is None or pop > best.get('population', 0):
                        best = r
            if best is None:
                best = geo_data['results'][0]
            lat = best['latitude']
            lon = best['longitude']
        weather_url = f'{OPEN_METEO_WEATHER_URL}?latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min&timezone=Asia/Shanghai&forecast_days=1'
        req2 = urllib.request.Request(weather_url, headers={'User-Agent': 'Mozilla/5.0'})
        resp2 = urllib.request.urlopen(req2, timeout=10)
        wdata = json.loads(resp2.read())
        tmax = wdata['daily']['temperature_2m_max'][0]
        tmin = wdata['daily']['temperature_2m_min'][0]
        tavg = round((tmax + tmin) / 2, 1)
        return tmax, tmin, tavg
    except Exception:
        return

def get_weather_cn(city_name):
    '''中国天气网获取天气（备用），返回(max,min,avg)或None'''

    try:
        city_code = get_city_code(city_name)
        if not city_code:
            return
        url = WEATHER_CN_URL.format(code=city_code)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        resp = urllib.request.urlopen(req, timeout=10)
        html = resp.read().decode('utf-8', errors='replace')
        matches = re.findall('<span>(.*?)</span>/<i>(.*?)</i>', html)
        if not matches:
            return
        high_str, low_str = matches[0]
        tmax = float(re.sub('[^\\d.-]', '', high_str))
        tmin = float(re.sub('[^\\d.-]', '', low_str))
        tavg = round((tmax + tmin) / 2, 1)
        return tmax, tmin, tavg
    except Exception:
        return

def get_weather(city_name):
    '''获取天气，多数据源依次尝试'''

    result = get_weather_openmeteo(city_name)
    if result:
        return result
    result = get_weather_cn(city_name)
    return result

def _resolve_city_coords(city_name):
    '''解析城市坐标为(lat, lon)，优先本地坐标库，其次Open-Meteo地理编码'''

    if city_name in CITY_COORDS:
        return CITY_COORDS[city_name]
    geo_url = f'{OPEN_METEO_GEO_URL}?name={urllib.parse.quote(city_name)}&count=10&language=zh'
    req = urllib.request.Request(geo_url, headers={'User-Agent': 'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=10)
    geo_data = json.loads(resp.read())
    if 'results' not in geo_data or not geo_data['results']:
        return
    best = None
    for r in geo_data['results']:
        if r.get('country_code') == 'CN':
            pop = r.get('population', 0)
            if best is None or pop > best.get('population', 0):
                best = r
    if best is None:
        best = geo_data['results'][0]
    return best['latitude'], best['longitude']

def get_weather_range(city_name, past_days=92, forecast_days=8):
    '''
    Open-Meteo API获取历史+未来每日温度（含今天）
    返回 {YYYY-MM-DD: {"tmax":.., "tmin":.., "tavg":..}} 或 None
    past_days最多92天，forecast_days最多16天
    免费API偶发限流(503)，内置3次重试提高成功率
    '''
    try:
        latlon = _resolve_city_coords(city_name)
        if not latlon:
            return None
        lat, lon = latlon
        weather_url = (
            f'{OPEN_METEO_WEATHER_URL}?latitude={lat}&longitude={lon}'
            f'&daily=temperature_2m_max,temperature_2m_min&timezone=Asia/Shanghai&past_days={int(past_days)}&forecast_days={int(forecast_days)}'
        )
        for attempt in range(3):
            try:
                req2 = urllib.request.Request(weather_url, headers={'User-Agent': 'Mozilla/5.0'})
                resp2 = urllib.request.urlopen(req2, timeout=15)
                wdata = json.loads(resp2.read())
                times = wdata['daily']['time']
                tmaxs = wdata['daily']['temperature_2m_max']
                tmins = wdata['daily']['temperature_2m_min']
                result = {}
                for i, d in enumerate(times):
                    tmax = tmaxs[i]
                    tmin = tmins[i]
                    if tmax is None or tmin is None:
                        continue
                    tavg = round((tmax + tmin) / 2, 1)
                    result[d] = {'tmax': tmax, 'tmin': tmin, 'tavg': tavg}
                return result if result else None
            except Exception:
                if attempt < 2:
                    time.sleep(2)
                continue
        return None
    except Exception:
        return None

def auto_update_weather(db_path, city_name):
    '''
程序启动时：获取最近窗口+未来7天气温，按试块从取样日期起回填温度
只写入"新增"或"数值有变化"的记录；数据已是最新时不重复写库。
（原实现每次启动都把全部试块×全部日期整批重写，试块多时会产生上千次写库操作，
  造成启动瞬间CPU占用很高、界面卡顿）
返回 (ok, count, msg)
'''

    try:
        records = hcb_db.gcxx_select_all(db_path)
        if not records:
            return (True, 0, '暂无试块，天气数据未更新')
        data = get_weather_range(city_name, past_days=92, forecast_days=8)
        if not data:
            return (False, 0, '天气自动更新失败（网络或城市配置问题）')
        existing = {}
        for t in hcb_db.skxx_select_all(db_path):
            existing[str(t.get('试块ID', '') or '').strip(), str(t.get('养护记录', '')).strip()] = t
        today = date.today()
        forecast_end = today + timedelta(days=7)
        payload = []
        for r in records:
            bid = r.get('id')
            sdate_str = r.get('取样日期', '')
            if not bid or not sdate_str:
                continue
            try:
                sd = datetime.strptime(sdate_str, '%Y-%m-%d').date()
            except Exception:
                continue
            d = sd
            while d <= forecast_end:
                key = d.strftime('%Y-%m-%d')
                w = data.get(key)
                if w:
                    old = existing.get((str(bid).strip(), key))
                    if _temp_unchanged(old, w):
                        pass
                    else:
                        payload.append((bid, key, w['tavg'], w['tmax'], w['tmin']))
                d += timedelta(days=1)
        if not payload:
            return (True, 0, '天气数据已是最新，无需更新')
        ok = hcb_db.skxx_upsert_batch(db_path, payload)
        if not ok:
            return (False, 0, '天气自动更新失败（写入数据库失败）')
    except Exception as e:
        return False, 0, f'天气自动更新出错: {e}'
    return True, len(payload), f'已自动更新{len(payload)}天温度数据'

def _temp_unchanged(old, w):
    '''判断已有温度记录与新获取的天气数值是否一致（用于跳过无变化的写库）'''

    if not old:
        return False
    try:
        return abs(float(old.get('温度记录', 0) or 0) - float(w['tavg'] or 0)) < 0.05 and abs(float(old.get('最高温度', 0) or 0) - float(w['tmax'] or 0)) < 0.05 and abs(float(old.get('最低温度', 0) or 0) - float(w['tmin'] or 0)) < 0.05
    except Exception:
        return False

def backfill_temperature(db_path, city_name, sample_date, block_id=None):
    '''
    从试块取样日期起到未来7天自动获取温度，按试块写入skxx表
    返回 (ok, count, msg)
    block_id 为试块记录id（gcxx.id）
    受Open-Meteo免费版历史窗口限制（约60天有效），超出窗口的历史日期将跳过
    '''

    try:
        if block_id is None:
            return (False, 0, '缺少试块ID，无法回填温度')
        if isinstance(sample_date, str):
            sample_date = datetime.strptime(sample_date, '%Y-%m-%d').date()
        elif isinstance(sample_date, datetime):
            sample_date = sample_date.date()
        today = date.today()
        forecast_end = today + timedelta(days=7)
        data = get_weather_range(city_name, past_days=92, forecast_days=8)
        if not data:
            return (False, 0, '天气数据获取失败（网络或城市配置问题）')
        records = []
        d = sample_date
        while d <= forecast_end:
            key = d.strftime('%Y-%m-%d')
            w = data.get(key)
            if w:
                records.append((block_id, key, w['tavg'], w['tmax'], w['tmin']))
            d += timedelta(days=1)
        if not records:
            return (False, 0, '试块日期超出可获取的天气窗口，无法回填温度')
        ok = hcb_db.skxx_upsert_batch(db_path, records)
        if not ok:
            return (False, 0, '温度数据写入数据库失败')
        return True, len(records), f'已自动获取并回填{len(records)}天温度数据'
    except Exception as e:
        return False, 0, f'温度回填出错: {e}'

def calc_tongyang_maturity(db_path, sample_date, block_id=None):
    '''
    计算同养试块的成熟度（累计温度，自取样日期起，按试块）
    返回 (累计温度, 累计天数)
    '''

    today = date.today()
    if isinstance(sample_date, str):
        sample_date = datetime.strptime(sample_date, '%Y-%m-%d').date()
    elif isinstance(sample_date, datetime):
        sample_date = sample_date.date()
    if sample_date >= today:
        return (0, 0)
    records = hcb_db.skxx_select_range(db_path, sample_date, today, block_id=block_id)
    total_temp = 0
    days = 0
    for r in records:
        avg = r.get('avg_temp', 0)
        if not avg:
            continue
        if isinstance(avg, (int, float)):
            total_temp += avg
            days += 1
    return round(total_temp, 1), days

def _block_maturity_from_temps(temps, sample_date, block_id, start_offset=0):
    '''从已加载的温度记录中计算某试块自同养开始日期起、截至今天的（累计温度, 累计天数）。
    同养开始日期 = 取样日期 + start_offset（0=从当天开始，1=从次日开始）。
    优先使用绑定到该试块的记录；仅当该试块还没有专属记录时，
    才按日期（>= 取样日期）兜底纳入旧库中未绑定试块的记录。'''

    today = date.today()
    bid_s = str(block_id).strip()
    own = {}
    unbound = {}
    for t in temps:
        d = str(t.get('养护记录', '') or '').strip()
        if not d:
            continue
        rid = str(t.get('试块ID', '') or '').strip()
        if rid == bid_s:
            own[d] = t
        else:
            if rid:
                continue
            if d not in unbound:
                unbound[d] = t
    chosen = own if own else unbound
    start_date = sample_date + timedelta(days=int(start_offset or 0))
    total = 0.0
    days = 0
    for d, t in chosen.items():
        try:
            dd = datetime.strptime(d, '%Y-%m-%d').date()
        except Exception:
            continue
        if dd < start_date or dd > today:
            continue
        total += float(t.get('温度记录', 0) or 0)
        days += 1
    return round(total, 1), days

def check_expiring_blocks(db_path, advance_days=ADVANCE_DAYS, tong_start_offset=0):
    '''
检测即将到期或已到期的试块
标养: 取样日期 + 28天到期
同养: 累计温度达600C*d 或 龄期达60天，任一满足即到期
返回到期试块列表（含标养/同养剩余天数）
说明：温度记录一次性读入内存后按试块计算，避免按试块反复访问数据库
      （原实现每个试块都要启动一次VBS读库，试块多时会拖慢启动并推高CPU占用）
'''

    records = hcb_db.gcxx_select_all(db_path)
    temps = hcb_db.skxx_select_all(db_path)
    today = date.today()
    deadline = today + timedelta(days=advance_days)
    blocks = []
    for r in records:
        sdate_str = r.get('取样日期', '')
        if not sdate_str:
            continue
        try:
            sample_date = datetime.strptime(sdate_str, '%Y-%m-%d').date()
        except Exception:
            continue
        alerts = []
        biaoyang_remain = None
        tongyang_remain = None
        if r.get('标养状态', '') != '已委托':
            by_due = sample_date + timedelta(days=BIAOYANG_DAYS)
            biaoyang_remain = (by_due - today).days
            if by_due <= deadline:
                days_left = biaoyang_remain
                alerts.append(('标养', by_due, days_left, None, None))
        if r.get('同养状态', '') != '已委托':
            ty_start = sample_date + timedelta(days=int(tong_start_offset or 0))
            ty_due_days = ty_start + timedelta(days=TONGYANG_MAX_DAYS)
            cum_temp, cum_days = _block_maturity_from_temps(temps, sample_date, r.get('id'), tong_start_offset)
            temp_reached = cum_temp >= TONGYANG_MAX_TEMP
            days_reached = today >= ty_due_days
            remain_by_days = (ty_due_days - today).days
            remain_by_temp = None
            if not temp_reached and cum_days > 0:
                avg_daily = cum_temp / cum_days
                if avg_daily > 0:
                    remain_by_temp = int((TONGYANG_MAX_TEMP - cum_temp) / avg_daily)
            if temp_reached:
                tongyang_remain = 0
            elif remain_by_temp is not None:
                tongyang_remain = min(remain_by_days, remain_by_temp)
            else:
                tongyang_remain = remain_by_days
            tongyang_remain = max(tongyang_remain, 0)
            if temp_reached or days_reached or ty_due_days <= deadline:
                if temp_reached:
                    reason = f'累计温度{cum_temp}C·d已达600C·d'
                    days_left = 0
                elif days_reached:
                    reason = f'龄期已达{TONGYANG_MAX_DAYS}天'
                    days_left = 0
                else:
                    reason = f'累计{cum_temp}C·d/{cum_days}天'
                    days_left = (ty_due_days - today).days
                alerts.append(('同养', ty_due_days, days_left, cum_temp, reason))
        if not alerts:
            continue
        blocks.append({'id': r['id'], 'date': sdate_str, 'project': r.get('工程名称', ''), 'part': r.get('工程部位', ''), 'grade': r.get('强度等级', ''), 'biaoyang_status': r.get('标养状态', ''), 'tongyang_status': r.get('同养状态', ''), 'biaoyang_remain': biaoyang_remain, 'tongyang_remain': tongyang_remain, 'alerts': alerts})
        continue
    return blocks

def format_alerts_message(blocks):
    '''格式化到期提醒消息'''

    if not blocks:
        return (None, None)
    lines = []
    total = 0
    for b in blocks:
        for alert_type, due_date, days_left, cum_temp, reason in b['alerts']:
            total += 1
            if days_left < 0:
                status = f'已过期{abs(days_left)}天'
            elif days_left == 0:
                status = '今天到期'
            else:
                status = f'还有{days_left}天到期'
            line = f'工程: {b['project']} | 部位: {b['part']}\n强度: {b['grade']} | 类型: {alert_type} | {status}\n取样: {b['date']}'
            if reason:
                line += f' | {reason}'
            lines.append(line)
    title = f'混凝土试块到期提醒 ({total}条)'
    message = '=============================================\n'.join(lines)
    message += '\n\n请做好送检准备！'
    return title, message

def show_notification(title, message):
    '''
    Windows系统通知弹窗（三重降级）：
    1. PowerShell toast 通知（非阻塞，3秒后自动退出）
    2. VBScript MessageBox（模态弹窗，需用户点击关闭）
    3. 控制台输出兜底
    '''
    ps_title = title.replace("'", "''")
    ps_message = message.replace("'", "''").replace('"', '`"')
    ps_script = (
        '[void] [System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms")\n'
        '$notify = New-Object System.Windows.Forms.NotifyIcon\n'
        '$notify.Icon = [System.Drawing.SystemIcons]::Information\n'
        '$notify.Visible = $true\n'
        f"$notify.BalloonTipTitle = '{ps_title}'\n"
        f"$notify.BalloonTipText = '{ps_message}'\n"
        '$notify.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::Warning\n'
        '$notify.ShowBalloonTip(10000)\n'
        'Start-Sleep -Seconds 3\n'
        '$notify.Dispose()\n'
    )
    try:
        _flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
        subprocess.run(
            ['powershell', '-NoProfile', '-Command', ps_script],
            timeout=10, capture_output=True, creationflags=_flags
        )
        return True
    except Exception:
        pass
    vbs_msg = message.replace('"', '""').replace('\n', '" & vbCrLf & "')
    vbs_title = title.replace('"', '""')
    vbs_code = f'MsgBox "{vbs_msg}", vbExclamation + vbSystemModal, "{vbs_title}"\r\n'
    from hcb_db import _run_vbs
    try:
        _run_vbs(vbs_code)
        return True
    except Exception:
        pass
    print(f'[{title}] {message}')
    return False

def send_email(smtp_server, port, sender, password, receiver, subject, body, use_ssl=True):
    '''
    发送邮件提醒
    返回 (success, message)
    '''

    try:
        msg = MIMEText(body, 'plain', 'utf-8')
        msg['Subject'] = subject
        msg['From'] = sender
        msg['To'] = receiver
        if use_ssl:
            server = smtplib.SMTP_SSL(smtp_server, port, timeout=30)
        else:
            server = smtplib.SMTP(smtp_server, port, timeout=30)
            server.starttls()
        server.login(sender, password)
        server.sendmail(sender, [receiver], msg.as_string())
        server.quit()
        return (True, '发送成功')
    except Exception as e:
        return False, f'发送失败: {e}'

def send_expiry_email(db_path, email_config, advance_days=ADVANCE_DAYS, tong_start_offset=0):
    '''
    发送到期提醒邮件
    email_config: dict with keys: smtp_server, port, sender, password, receiver, use_ssl
    '''

    blocks = check_expiring_blocks(db_path, advance_days, tong_start_offset)
    if not blocks:
        return (True, '无到期试块，跳过发送')
    title, message = format_alerts_message(blocks)
    if not title:
        return (True, '无到期试块，跳过发送')
    ok, msg = send_email(email_config['smtp_server'], int(email_config['port']), email_config['sender'], email_config['password'], email_config['receiver'], title, message, email_config.get('use_ssl', True))
    return ok, msg

def export_to_csv(data, filepath, headers=None):
    '''
    导出数据到CSV
    data: 字典列表
    headers: 列名列表(可选)
    '''

    if not data:
        return (False, '无数据可导出')
    try:
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            if headers:
                writer.writerow(headers)
                for row in data:
                    writer.writerow([row.get(h, '') for h in headers])
            else:
                keys = list(data[0].keys())
                writer.writerow(keys)
                for row in data:
                    writer.writerow([row.get(k, '') for k in keys])
        return True, filepath
    except Exception as e:
        return False, str(e)

def export_to_excel(data, filepath, headers=None, sheet_name='数据'):
    '''
    导出数据到Excel (需要openpyxl)
    '''

    try:
        from openpyxl import Workbook
        from openpyxl.styles import (Font, Alignment, PatternFill, Border, Side)
    except ImportError:
        return export_to_csv(data, filepath.replace('.xlsx', '.csv'), headers)
    if not data:
        return (False, '无数据可导出')
    try:
        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name
        header_font = Font(name='微软雅黑', size=11, bold=True, color='FFFFFF')
        header_fill = PatternFill(start_color='2196F3', end_color='2196F3', fill_type='solid')
        center_align = Alignment(horizontal='center', vertical='center')
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
        keys = headers if headers else list(data[0].keys())
        for col_idx, key in enumerate(keys, 1):
            cell = ws.cell(row=1, column=col_idx, value=key)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = thin_border
        for row_idx, row in enumerate(data, 2):
            for col_idx, key in enumerate(keys, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=str(row.get(key, '')))
                cell.border = thin_border
                cell.alignment = center_align
        for col_idx in range(1, len(keys) + 1):
            max_len = len(str(keys[col_idx - 1]))
            for row_idx in range(2, len(data) + 2):
                val = ws.cell(row=row_idx, column=col_idx).value
                if not val:
                    continue
                if len(str(val)) > max_len:
                    max_len = len(str(val))
            ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = min(max_len + 4, 50)
        wb.save(filepath)
    except Exception as e:
        return False, str(e)
    return True, filepath

DAILY_REFRESH_HOURS = (9, 15)

def next_daily_slot(now, hours=DAILY_REFRESH_HOURS):
    '''返回严格晚于 now 的下一个每日刷新时刻（datetime）。
    hours 为小时集合；若今天所有时点都已过或正好等于 now，则返回明天的第一个时点。
    （比较用 > now，避免正好命中时重复触发。）'''

    hs = sorted(hours)
    for h in hs:
        cand = now.replace(hour=h, minute=0, second=0, microsecond=0)
        if cand > now:
            return cand
    return (now + timedelta(days=1)).replace(hour=hs[0], minute=0, second=0, microsecond=0)

