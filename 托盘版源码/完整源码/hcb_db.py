'''
数据库操作层 - 通过32位VBScript代理读写Access 97数据库

技术方案：
  系统只有32位Jet OLEDB 4.0驱动，64位Python无法直接使用。
  通过生成GBK编码的VBS脚本，用bat包装chcp 936 + 32位cscript执行，
  实现中文路径和中文字段名的正确处理。
'''

import os
import sys
import subprocess
import json
import threading
import uuid
from datetime import datetime, date
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMP_DIR = os.path.join(BASE_DIR, '_temp')
try:
    os.makedirs(TEMP_DIR, exist_ok=True)
    _wtest = os.path.join(TEMP_DIR, '.wtest')
    with open(_wtest, 'w', encoding='utf-8') as _f:
        _f.write('1')
    os.remove(_wtest)
except Exception:
    import tempfile as _tempfile
    TEMP_DIR = os.path.join(_tempfile.gettempdir(), 'hcb_temp')
    os.makedirs(TEMP_DIR, exist_ok=True)
VBS_PATH = os.path.join(TEMP_DIR, 'hcb_db_helper.vbs')
BAT_PATH = os.path.join(TEMP_DIR, 'hcb_db_run.bat')

def _vbs_escape(s):
    '''转义VBScript字符串中的双引号'''

    if s is None:
        return ''
    return str(s).replace('"', '""')

_NO_WINDOW = 0
if os.name == 'nt':
    _NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_SCHEMA_DONE = set()
_VBS_LOCK = threading.Lock()

def _cleanup_stale_vbs():
    '''清理上一次运行遗留的临时VBS脚本'''
    try:
        for fn in os.listdir(TEMP_DIR):
            if not fn.startswith('hcb_'):
                continue
            if fn.endswith('.vbs'):
                try:
                    os.remove(os.path.join(TEMP_DIR, fn))
                except Exception:
                    continue
    except Exception:
        return


_cleanup_stale_vbs()


def _run_vbs(vbs_code):
    '''
    执行VBScript代码并返回输出
    用32位cscript + chcp 936 解决中文路径和字段名编码问题；
    每次调用使用独立临时脚本（避免多线程互相覆盖），执行后立即删除；
    并用全局串行锁保证同一时刻只有一次数据库访问，避免并发锁等待导致界面卡死。
    '''
    vbs_path = os.path.join(TEMP_DIR, 'hcb_%d_%s.vbs' % (os.getpid(), uuid.uuid4().hex[:10]))
    with _VBS_LOCK:
        try:
            with open(vbs_path, 'w', encoding='gbk') as f:
                f.write(vbs_code)
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            try:
                result = subprocess.run(
                    ['C:\\Windows\\SysWOW64\\cscript.exe', '//nologo', '//T:20', vbs_path],
                    capture_output=True, timeout=30, encoding='gbk',
                    creationflags=_NO_WINDOW, startupinfo=si
                )
                output = result.stdout or ''
                if isinstance(output, bytes):
                    output = output.decode('gbk', errors='replace')
                return output.rstrip('\r\n')
            except subprocess.TimeoutExpired:
                return 'TIMEOUT'
            except Exception as e:
                return f'ERROR: {e}'
        finally:
            try:
                os.remove(vbs_path)
            except Exception:
                pass

def _format_date_for_access(d):
    '''将日期格式化为Access SQL可识别的 #YYYY-MM-DD# 格式'''

    if isinstance(d, str):
        return d
    if isinstance(d, (date, datetime)):
        return d.strftime('%Y-%m-%d')
    return str(d)

def ensure_schema(db_path):
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nSub EnsureCol(tbl, col, ctype)\n    On Error Resume Next\n    Set rsTmp = conn.Execute("SELECT * FROM [" & tbl & "] WHERE 1=0")\n    If Err.Number <> 0 Then\n        WScript.Echo "TABLE_ERROR:" & Err.Description\n        WScript.Quit\n    End If\n    If rsTmp Is Nothing Then\n        WScript.Echo "TABLE_ERROR:" & Err.Description\n        WScript.Quit\n    End If\n    hasCol = False\n    For Each fld In rsTmp.Fields\n        If fld.Name = col Then hasCol = True\n    Next\n    rsTmp.Close\n    If Not hasCol Then\n        conn.Execute "ALTER TABLE [" & tbl & "] ADD COLUMN [" & col & "] " & ctype\n        If Err.Number <> 0 Then\n            WScript.Echo "ALTER_ERROR:" & Err.Description\n            WScript.Quit\n        End If\n        WScript.Echo "ADDED:" & tbl & "." & col\n    End If\nEnd Sub\n\nEnsureCol "gcxx", "标养委托日期", "DATETIME"\nEnsureCol "gcxx", "同养委托日期", "DATETIME"\nEnsureCol "skxx", "试块ID", "LONG"\nconn.Close\nWScript.Echo "OK"\n'
    output = _run_vbs(vbs_code)
    if 'DB_ERROR' in output or 'TABLE_ERROR' in output or 'ALTER_ERROR' in output:
        return False, output
    added = [ln for ln in output.splitlines() if ln.startswith('ADDED:')]
    if 'OK' in output:
        if added:
            return True, '已补齐字段: ' + ', '.join(added)
        return (True, '表结构已是最新')
    return False, output

def ensure_schema_once(db_path):
    '''确保结构最新：每个进程对同一个库只补一次字段（幂等、开销极小）'''

    try:
        key = os.path.abspath(db_path)
    except Exception:
        key = str(db_path)
    if key in _SCHEMA_DONE:
        return (True, '已检查')
    ok, msg = ensure_schema(db_path)
    if ok:
        _SCHEMA_DONE.add(key)
    return ok, msg

def gcxx_select_all(db_path):
    vbs_code = f'On Error Resume Next\nDim gIdx\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nsql = "SELECT * FROM gcxx ORDER BY [取样日期] DESC"\nSet rs = conn.Execute(sql)\nIf rs Is Nothing Then\n    WScript.Echo "SQL_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\nDim results\nresults = ""\ngIdx = 0\nDo While Not rs.EOF\n    gIdx = gIdx + 1\n    If gIdx > 500000 Then Exit Do\n    sid = rs.Fields("id").Value\n    sdate = rs.Fields("取样日期").Value\n    proj = rs.Fields("工程名称").Value\n    part = rs.Fields("工程部位").Value\n    grade = rs.Fields("强度等级").Value\n    bstatus = rs.Fields("标养状态").Value\n    tstatus = rs.Fields("同养状态").Value\n    bcount = rs.Fields("标养组数").Value\n    tcount = rs.Fields("同养组数").Value\n    dcount = rs.Fields("拆模组数").Value\n    Err.Clear\n    bdate = rs.Fields("标养委托日期").Value\n    Err.Clear\n    tdate = rs.Fields("同养委托日期").Value\n    Err.Clear\n    If IsDate(sdate) Then\n        sdateStr = Year(sdate) & "-" & Right("0" & Month(sdate), 2) & "-" & Right("0" & Day(sdate), 2)\n    Else\n        sdateStr = ""\n    End If\n    If IsDate(bdate) Then\n        bdateStr = Year(bdate) & "-" & Right("0" & Month(bdate), 2) & "-" & Right("0" & Day(bdate), 2)\n    Else\n        bdateStr = ""\n    End If\n    If IsDate(tdate) Then\n        tdateStr = Year(tdate) & "-" & Right("0" & Month(tdate), 2) & "-" & Right("0" & Day(tdate), 2)\n    Else\n        tdateStr = ""\n    End If\n    results = results & sid & Chr(9) & sdateStr & Chr(9) & proj & Chr(9) & part & Chr(9) & grade & Chr(9) & bstatus & Chr(9) & tstatus & Chr(9) & bcount & Chr(9) & tcount & Chr(9) & dcount & Chr(9) & bdateStr & Chr(9) & tdateStr & vbCrLf\n    rs.MoveNext\nLoop\nrs.Close\nconn.Close\nWScript.Echo results'
    output = _run_vbs(vbs_code)
    if 'DB_ERROR' in output or 'SQL_ERROR' in output or 'TIMEOUT' in output or output.startswith('ERROR'):
        return []
    records = []
    for line in output.rstrip('\r\n').split('\n'):
        line = line.rstrip('\r\n')
        if line.strip():
            parts = line.split('\t')
            if len(parts) < 11:
                continue
            parts = (parts + [''] * 12)[:12]
            try:
                records.append({'id': parts[0], '取样日期': parts[1], '工程名称': parts[2], '工程部位': parts[3], '强度等级': parts[4], '标养状态': parts[5], '同养状态': parts[6], '标养组数': parts[7], '同养组数': parts[8], '拆模组数': parts[9], '标养委托日期': parts[10], '同养委托日期': parts[11]})
            except Exception:
                continue
    return records

def gcxx_insert(db_path, sample_date, project, part, grade, b_status='未委托', t_status='未委托', b_count='1', t_count='1', d_count='0'):
    date_str = _format_date_for_access(sample_date)
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nsql = "INSERT INTO gcxx ([取样日期], [工程名称], [工程部位], [强度等级], [标养状态], [同养状态], [标养组数], [同养组数], [拆模组数]) VALUES (#{date_str}#, \'{_vbs_escape(project)}\', \'{_vbs_escape(part)}\', \'{_vbs_escape(grade)}\', \'{_vbs_escape(b_status)}\', \'{_vbs_escape(t_status)}\', \'{_vbs_escape(b_count)}\', \'{_vbs_escape(t_count)}\', \'{_vbs_escape(d_count)}\')"\nconn.Execute sql\nIf Err.Number <> 0 Then\n    WScript.Echo "SQL_ERROR:" & Err.Description\nElse\n    Set rsNew = conn.Execute("SELECT @@IDENTITY AS new_id")\n    newId = rsNew("new_id").Value\n    rsNew.Close\n    WScript.Echo "OK|" & newId\nEnd If\nconn.Close'
    output = _run_vbs(vbs_code)
    if 'OK' in output and 'SQL_ERROR' not in output:
        new_id = None
        try:
            tail = output.split('OK|', 1)[1].strip().split('\n')[0].strip()
            if tail.isdigit():
                new_id = tail
        except Exception:
            new_id = None
        return True, new_id
    return (False, None)

def gcxx_update(db_path, record_id, sample_date, project, part, grade, b_status, t_status, b_count, t_count, d_count):
    '''更新一条工程信息记录'''

    date_str = _format_date_for_access(sample_date)
    vbs_code = f'On Error Resume Next\r\nSet conn = CreateObject("ADODB.Connection")\r\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\r\nconn.Open connStr\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "DB_ERROR:" & Err.Description\r\n    WScript.Quit\r\nEnd If\r\n\r\nsql = "UPDATE gcxx SET [取样日期]=#{date_str}#, [工程名称]=\'{_vbs_escape(project)}\', [工程部位]=\'{_vbs_escape(part)}\', [强度等级]=\'{_vbs_escape(grade)}\', [标养状态]=\'{_vbs_escape(b_status)}\', [同养状态]=\'{_vbs_escape(t_status)}\', [标养组数]=\'{_vbs_escape(b_count)}\', [同养组数]=\'{_vbs_escape(t_count)}\', [拆模组数]=\'{_vbs_escape(d_count)}\' WHERE [id]={record_id}"\r\nconn.Execute sql\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "SQL_ERROR:" & Err.Description\r\nElse\r\n    WScript.Echo "OK"\r\nEnd If\r\nconn.Close\r\n'
    output = _run_vbs(vbs_code)
    return 'OK' in output and 'SQL_ERROR' not in output

def gcxx_delete(db_path, record_id):
    '''删除一条工程信息记录'''

    vbs_code = f'On Error Resume Next\r\nSet conn = CreateObject("ADODB.Connection")\r\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\r\nconn.Open connStr\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "DB_ERROR:" & Err.Description\r\n    WScript.Quit\r\nEnd If\r\n\r\nsql = "DELETE FROM gcxx WHERE [id]={record_id}"\r\nconn.Execute sql\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "SQL_ERROR:" & Err.Description\r\nElse\r\n    WScript.Echo "OK"\r\nEnd If\r\nconn.Close\r\n'
    output = _run_vbs(vbs_code)
    return 'OK' in output and 'SQL_ERROR' not in output

def gcxx_update_status(db_path, record_id, field, status, entrust_field=None, entrust_date=None):
    entrust_sql = ''
    if entrust_field and entrust_date:
        ed = _format_date_for_access(entrust_date)
        entrust_sql = f', [{entrust_field}]=#{ed}#'
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nsql = "UPDATE gcxx SET [{field}]=\'{_vbs_escape(status)}\'{entrust_sql} WHERE [id]={record_id}"\nconn.Execute sql\nIf Err.Number <> 0 Then\n    WScript.Echo "SQL_ERROR:" & Err.Description\nElse\n    WScript.Echo "OK"\nEnd If\nconn.Close'
    output = _run_vbs(vbs_code)
    return 'OK' in output and 'SQL_ERROR' not in output

def skxx_select_all(db_path, block_id=None):
    ensure_schema_once(db_path)
    where_sql = ''
    if block_id is not None:
        bid = int(block_id)
        where_sql = f' WHERE [试块ID]={bid}'
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nsql = "SELECT * FROM skxx{where_sql} ORDER BY [养护记录] ASC"\nSet rs = conn.Execute(sql)\nIf rs Is Nothing Then\n    WScript.Echo "SQL_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\nDim results\nresults = ""\nDim gIdx\ngIdx = 0\nDo While Not rs.EOF\n    gIdx = gIdx + 1\n    If gIdx > 500000 Then Exit Do\n    sid = rs.Fields("id").Value\n    Err.Clear\n    bid2 = rs.Fields("试块ID").Value\n    Err.Clear\n    rdate = rs.Fields("养护记录").Value\n    tavg = rs.Fields("温度记录").Value\n    tmax = rs.Fields("最高温度").Value\n    tmin = rs.Fields("最低温度").Value\n    If IsDate(rdate) Then\n        rdateStr = Year(rdate) & "-" & Right("0" & Month(rdate), 2) & "-" & Right("0" & Day(rdate), 2)\n    Else\n        rdateStr = ""\n    End If\n    results = results & sid & Chr(9) & bid2 & Chr(9) & rdateStr & Chr(9) & tavg & Chr(9) & tmax & Chr(9) & tmin & vbCrLf\n    rs.MoveNext\nLoop\nrs.Close\nconn.Close\nWScript.Echo results'
    output = _run_vbs(vbs_code)
    if 'DB_ERROR' in output or 'SQL_ERROR' in output or 'TIMEOUT' in output or output.startswith('ERROR'):
        return []
    records = []
    for line in output.split(chr(10)):
        line = line.rstrip(chr(13))
        if line.strip():
            parts = line.split(chr(9))
            if len(parts) < 2:
                continue
            parts = (parts + [''] * 6)[:6]
            try:
                records.append({'id': parts[0], '试块ID': parts[1] if len(parts) > 1 else '', '养护记录': parts[2], '温度记录': float(parts[3]) if parts[3] else 0, '最高温度': float(parts[4]) if parts[4] else 0, '最低温度': float(parts[5]) if parts[5] else 0})
            except Exception:
                continue
    return records

def skxx_upsert(db_path, block_id, record_date, t_avg, t_max, t_min):
    '''
    插入或更新某试块某天的温度记录
    如果当天已有记录则更新，否则插入新记录
    '''

    try:
        bid = int(block_id)
    except (TypeError, ValueError):
        bid = 0
    ensure_schema_once(db_path)
    date_str = _format_date_for_access(record_date)
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nsql_check = "SELECT COUNT(*) AS cnt FROM skxx WHERE [试块ID]={bid} AND [养护记录]=#{date_str}#"\nSet rs = conn.Execute(sql_check)\ncnt = rs("cnt").Value\nrs.Close\n\nIf cnt > 0 Then\n    sql_update = "UPDATE skxx SET [温度记录]={t_avg}, [最高温度]={t_max}, [最低温度]={t_min} WHERE [试块ID]={bid} AND [养护记录]=#{date_str}#"\n    conn.Execute sql_update\n    WScript.Echo "UPDATED"\nElse\n    sql_insert = "INSERT INTO skxx ([试块ID], [养护记录], [温度记录], [最高温度], [最低温度]) VALUES ({bid}, #{date_str}#, {t_avg}, {t_max}, {t_min})"\n    conn.Execute sql_insert\n    WScript.Echo "INSERTED"\nEnd If\n\nIf Err.Number <> 0 Then\n    WScript.Echo "SQL_ERROR:" & Err.Description\nElse\n    WScript.Echo "OK"\nEnd If\nconn.Close'
    output = _run_vbs(vbs_code)
    return ('OK' in output or 'UPDATED' in output or 'INSERTED' in output) and 'SQL_ERROR' not in output

def skxx_upsert_batch(db_path, records):
    '''
    批量插入或更新温度记录（一次VBS调用完成）
    records: list of (block_id, date_str, t_avg, t_max, t_min)
    返回 True/False
    '''

    if not records:
        return True
    ensure_schema_once(db_path)
    lines_out = []
    for rec in records:
        bid, d, avg, mx, mn = rec
        try:
            bid_i = int(bid)
        except (TypeError, ValueError):
            bid_i = 0
        lines_out.append(f'{bid_i}|{_format_date_for_access(d)}|{avg}|{mx}|{mn}')
    CHUNK = 200
    ok_all = True
    for i in range(0, len(lines_out), CHUNK):
        if _run_batch_vbs(db_path, lines_out[i:i + CHUNK]):
            continue
        ok_all = False
    return ok_all

def _run_batch_vbs(db_path, lines_out):
    payload = ';'.join(lines_out)
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\ndata = "{payload}"\nrows = Split(data, ";")\ngIdx = 0\nFor Each row In rows\n    gIdx = gIdx + 1\n    If gIdx > 500000 Then Exit For\n    If Len(row) > 0 Then\n        parts = Split(row, "|")\n        bid = CLng(parts(0))\n        d0 = parts(1)\n        avg = CDbl(parts(2))\n        mx = CDbl(parts(3))\n        mn = CDbl(parts(4))\n        sql_check = "SELECT COUNT(*) AS cnt FROM skxx WHERE [试块ID]=" & bid & " AND [养护记录]=#" & d0 & "#"\n        Set rs = conn.Execute(sql_check)\n        If rs Is Nothing Then\n            WScript.Echo "SQL_ERROR:" & Err.Description\n            conn.Close\n            WScript.Quit\n        End If\n        cnt = rs("cnt").Value\n        rs.Close\n        If cnt > 0 Then\n            sql_update = "UPDATE skxx SET [温度记录]=" & avg & ", [最高温度]=" & mx & ", [最低温度]=" & mn & " WHERE [试块ID]=" & bid & " AND [养护记录]=#" & d0 & "#"\n            conn.Execute sql_update\n        Else\n            sql_insert = "INSERT INTO skxx ([试块ID], [养护记录], [温度记录], [最高温度], [最低温度]) VALUES (" & bid & ", #" & d0 & "#, " & avg & ", " & mx & ", " & mn & ")"\n            conn.Execute sql_insert\n        End If\n        If Err.Number <> 0 Then\n            WScript.Echo "SQL_ERROR:" & Err.Description\n            conn.Close\n            WScript.Quit\n        End If\n    End If\nNext\nconn.Close\nWScript.Echo "OK"\n'
    output = _run_vbs(vbs_code)
    return 'OK' in output and 'SQL_ERROR' not in output

def skxx_select_range(db_path, start_date, end_date, block_id=None):
    start_str = _format_date_for_access(start_date)
    end_str = _format_date_for_access(end_date)
    if block_id is not None:
        ensure_schema_once(db_path)
    where_sql = ''
    if block_id is not None:
        bid = int(block_id)
        where_sql = f' AND [试块ID]={bid}'
    vbs_code = f'On Error Resume Next\nSet conn = CreateObject("ADODB.Connection")\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\nconn.Open connStr\nIf Err.Number <> 0 Then\n    WScript.Echo "DB_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\n\nsql = "SELECT * FROM skxx WHERE [养护记录]>=#{start_str}# AND [养护记录]<=#{end_str}#{where_sql} ORDER BY [养护记录] ASC"\nSet rs = conn.Execute(sql)\nIf rs Is Nothing Then\n    WScript.Echo "SQL_ERROR:" & Err.Description\n    WScript.Quit\nEnd If\nDim results\nresults = ""\nDim gIdx\ngIdx = 0\nDo While Not rs.EOF\n    gIdx = gIdx + 1\n    If gIdx > 500000 Then Exit Do\n    rdate = rs.Fields("养护记录").Value\n    tavg = rs.Fields("温度记录").Value\n    If IsDate(rdate) Then\n        rdateStr = Year(rdate) & "-" & Right("0" & Month(rdate), 2) & "-" & Right("0" & Day(rdate), 2)\n    Else\n        rdateStr = ""\n    End If\n    results = results & rdateStr & Chr(9) & tavg & vbCrLf\n    rs.MoveNext\nLoop\nrs.Close\nconn.Close\nWScript.Echo results'
    output = _run_vbs(vbs_code)
    if 'DB_ERROR' in output or 'SQL_ERROR' in output or 'TIMEOUT' in output or output.startswith('ERROR'):
        return []
    records = []
    for line in output.split(chr(10)):
        line = line.rstrip(chr(13))
        if line.strip():
            parts = line.split(chr(9))
            if len(parts) < 2:
                continue
            try:
                records.append({'date': parts[0], 'avg_temp': float(parts[1]) if parts[1] else 0})
            except Exception:
                continue
    return records

def skxx_delete(db_path, record_id):
    '''删除一条温度记录'''

    vbs_code = f'On Error Resume Next\r\nSet conn = CreateObject("ADODB.Connection")\r\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\r\nconn.Open connStr\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "DB_ERROR:" & Err.Description\r\n    WScript.Quit\r\nEnd If\r\n\r\nsql = "DELETE FROM skxx WHERE [id]={record_id}"\r\nconn.Execute sql\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "SQL_ERROR:" & Err.Description\r\nElse\r\n    WScript.Echo "OK"\r\nEnd If\r\nconn.Close\r\n'
    output = _run_vbs(vbs_code)
    return 'OK' in output and 'SQL_ERROR' not in output

def test_connection(db_path):
    '''测试数据库连接是否正常'''

    vbs_code = f'On Error Resume Next\r\nSet conn = CreateObject("ADODB.Connection")\r\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\r\nconn.Open connStr\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "DB_ERROR:" & Err.Description\r\n    WScript.Quit\r\nEnd If\r\nSet rs1 = conn.Execute("SELECT COUNT(*) AS cnt FROM gcxx")\r\nWScript.Echo "gcxx:" & rs1("cnt").Value\r\nrs1.Close\r\nSet rs2 = conn.Execute("SELECT COUNT(*) AS cnt FROM skxx")\r\nWScript.Echo "skxx:" & rs2("cnt").Value\r\nrs2.Close\r\nconn.Close\r\nWScript.Echo "OK"\r\n'
    output = _run_vbs(vbs_code)
    if 'DB_ERROR' in output:
        return False, output
    return True, output

def create_db(db_path):
    '''
    通过 VBS + ADOX 创建一个空的 Access 97 数据库并创建所需表结构。
    表结构：gcxx、skxx、csbm、zcxx
    '''

    import tempfile
    vbs_path = os.path.join(tempfile.gettempdir(), 'hcb_create_db.vbs')
    vbs_code = f'On Error Resume Next\r\nSet cat = CreateObject("ADOX.Catalog")\r\nconnStr = "Provider=Microsoft.Jet.OLEDB.4.0;Data Source={_vbs_escape(db_path)};"\r\ncat.Create connStr\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "CREATE_ERROR:" & Err.Description\r\n    WScript.Quit\r\nEnd If\r\n\r\nSet conn = CreateObject("ADODB.Connection")\r\nconn.Open connStr\r\n\r\nconn.Execute "CREATE TABLE gcxx (id COUNTER PRIMARY KEY, 取样日期 DATETIME, 工程名称 TEXT(255), 工程部位 TEXT(255), 强度等级 TEXT(50), 标养状态 TEXT(50), 同养状态 TEXT(50), 标养组数 TEXT(50), 同养组数 TEXT(50), 拆模组数 TEXT(50), 标养委托日期 DATETIME, 同养委托日期 DATETIME)"\r\nconn.Execute "CREATE TABLE skxx (id COUNTER PRIMARY KEY, 试块ID LONG, 养护记录 DATETIME, 温度记录 DOUBLE, 最高温度 DOUBLE, 最低温度 DOUBLE)"\r\nconn.Execute "CREATE TABLE csbm (id COUNTER PRIMARY KEY, 城市名称 TEXT(100), 城市编码 TEXT(20))"\r\nconn.Execute "CREATE TABLE zcxx (id COUNTER PRIMARY KEY, 首次运行 DATETIME, 机器码 TEXT(100))"\r\n\r\nIf Err.Number <> 0 Then\r\n    WScript.Echo "TABLE_ERROR:" & Err.Description\r\nElse\r\n    WScript.Echo "OK"\r\nEnd If\r\nconn.Close\r\n'
    with open(vbs_path, 'w', encoding='gbk') as f:
        f.write(vbs_code)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    try:
        result = subprocess.run(['C:\\Windows\\SysWOW64\\cscript.exe', '//nologo', '//T:30', vbs_path], capture_output=True, timeout=45, encoding='gbk', creationflags=_NO_WINDOW, startupinfo=si)
        output = result.stdout or ''
        if isinstance(output, bytes):
            output = output.decode('gbk', errors='replace')
        output = output.strip()
    except subprocess.TimeoutExpired:
        return (False, 'TIMEOUT')
    except Exception as e:
        return False, str(e)
    success = 'OK' in output and 'ERROR' not in output
    return success, output

# WARNING: Decompyle incomplete
