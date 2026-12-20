"""Versioned, local-only link proposals. No credentials, publishing or outbound calls."""
import json
import workflow as flow

SCHEMA = 'carbdesk.1rwa.v1'


def eligible(c, event_id=None):
    sql = """SELECT i.doc, r.doc, a.status, a.note, a.at
             FROM inbox i
             JOIN revisions r ON r.id=i.id AND r.v=i.v
             LEFT JOIN receipts a ON a.event=i.event
             WHERE i.active=1
             AND NOT EXISTS (SELECT 1 FROM revisions n WHERE n.id=i.id AND n.v>i.v)"""
    params = ()
    if event_id is not None:
        sql += ' AND i.event=?'
        params = (event_id,)
    for raw, source_doc, status, note, at in c.execute(sql + ' ORDER BY i.rowid DESC', params):
        doc, event = json.loads(source_doc), json.loads(raw)
        try:
            flow.check(c, doc, 'bridge')
        except flow.Rejected:
            continue
        if not doc['reviewed'] or not doc['asset_id'] or flow.generate(doc)['rwa'] != event:
            continue
        yield {**event, 'receipt_status': status or 'pending',
               'receipt_note': note or '', 'receipt_at': at}


def events(c):
    return {'schema': SCHEMA, 'events': list(eligible(c))}


def acknowledge(c, data):
    """Called inside the same immediate transaction as authorization and state checks."""
    flow.need(set(data) <= {'event_id', 'status', 'note'}, '回执包含非约定字段。')
    event_id = flow.field(data, 'event_id', 180)
    status = flow.field(data, 'status', 16)
    note = flow.field(data, 'note', 240, required=False)
    flow.need(status in ('accepted', 'rejected'), '请选择接收或退回。')
    event = next(eligible(c, event_id), None)
    flow.need(event is not None, '事件已失效或尚未生成。', 404)
    duplicate = event['receipt_status'] != 'pending'
    if duplicate:
        flow.need((status, note) == (event['receipt_status'], event['receipt_note']),
                  '已存在不同回执，请先刷新。', 409)
        at = event['receipt_at']
    else:
        at = flow.now()
        c.execute('INSERT INTO receipts(event,status,note,at) VALUES(?,?,?,?)',
                  (event_id, status, note, at))
        flow.audit(c, 'local_1rwa_' + status, event_id, event['version'])
    return {'receipt': {'event_id': event_id, 'status': status, 'note': note, 'at': at},
            'duplicate': duplicate}
