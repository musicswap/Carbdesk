"""Offline draft for Singapore's Greenhouse Gas Emissions By Sector, Annual.

fixtures/sector.sample.csv is a synthetic CSV reproduction of three published
2023 values for testing, not a full official export. The operator must verify the
source and access date independently. No network, storage, or publication calls.
"""
import argparse
import csv
from datetime import date
from decimal import Decimal
import io
import json
from pathlib import Path
import re

SOURCE = 'https://data.gov.sg/datasets/d_1b8dcef6bf32ece26deca60e59d99f71/view'
LICENCE = 'https://data.gov.sg/open-data-licence'
SECTORS = {
    'Primary Emissions - Industry': '工业',
    'Primary Emissions - Power': '电力',
    'Primary Emissions - Transport': '交通运输',
}
MAX_BYTES = 1024 * 1024


def make_draft(stream, year, accessed, *, confirm_origin=False):
    """Return a pending draft containing only headings and three aggregate values."""
    if confirm_origin is not True:
        raise ValueError('请先核对文件来源及使用条件。')
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', accessed):
        raise ValueError('访问日期需为 YYYY-MM-DD。')
    try:
        stamp = date.fromisoformat(accessed)
    except ValueError:
        raise ValueError('访问日期无效。') from None
    if not re.fullmatch(r'20[0-9]{2}', year) or int(year) > stamp.year:
        raise ValueError('数据年份无效或晚于访问年份。')

    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if (not header or header[0] != 'Data Series' or year not in header
            or len(set(header)) != len(header)
            or any(not re.fullmatch(r'20[0-9]{2}', x) for x in header[1:])):
        raise ValueError('表头须包含 Data Series 和不重复的年份列，且包含所选年份。')
    column = header.index(year)
    values = {}
    for row in reader:
        if len(row) != len(header):
            raise ValueError('CSV 行列数不一致。')
        key = row[0]
        if key not in SECTORS:
            continue
        if key in values:
            raise ValueError('所选类别重复，请核对原始文件。')
        raw = row[column]
        if not re.fullmatch(r'(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,4})?', raw):
            raise ValueError('占比须为普通十进制数，不允许单位、空格、公式或缺失值。')
        if not 0 <= Decimal(raw) <= 100:
            raise ValueError('占比须在 0 至 100 之间。')
        values[key] = raw
    if len(values) != len(SECTORS):
        raise ValueError('缺少工业、电力或交通运输的直接排放数据。')
    if sum(Decimal(n) for n in values.values()) > 100:
        raise ValueError('三项合计超过 100%，需人工核对口径或舍入。')

    summary = f'{year} 年新加坡直接排放占比（节选）｜' + '、'.join(
        f'{name} {values[key]}%' for key, name in SECTORS.items()) + '。'
    body = (f'{summary}\n\n仅展示 Primary Emissions 的三个行业，未与间接排放相加。'
            '行业排放占比无法说明碳信用签发量、成交量或可交付库存。\n\n'
            '新加坡统计局 · Greenhouse Gas Emissions By Sector, Annual\n'
            f'于 {accessed} 访问 data.gov.sg，中文节选。\n{SOURCE}\n'
            f'Singapore Open Data Licence v1.0 · {LICENCE}\n'
            '本稿由编辑独立整理，未获政府背书。')
    return dict(id=f'CD-SG-{year}', title=f'{year} 年新加坡直接排放主要来自哪些行业？',
                body=body, summary=summary, category='数据图解', asset_id='', stage='',
                version=0, source=SOURCE, source_date=year, rights='allowed')


def main():
    parser = argparse.ArgumentParser(description='从新加坡分行业排放 CSV 生成本地待审 JSON。')
    parser.add_argument('csv_file', type=Path)
    parser.add_argument('--year', required=True)
    parser.add_argument('--accessed', required=True, help='核对或下载原数据集的日期 YYYY-MM-DD')
    parser.add_argument('--confirm-origin', action='store_true', required=True,
                        help='确认已核对来源、数据口径与开放许可。来源为 ' + SOURCE)
    args = parser.parse_args()
    path = args.csv_file
    if path.suffix.lower() != '.csv' or path.is_symlink() or not path.is_file():
        parser.error('仅接受本地 CSV 常规文件。')
    try:
        with path.open('rb') as file:
            data = file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or b'\0' in data:
            parser.error('文件超过 1 MiB 或包含无效字符。')
        stream = io.StringIO(data.decode('utf-8-sig'), newline='')
        draft = make_draft(stream, args.year, args.accessed, confirm_origin=args.confirm_origin)
    except (OSError, UnicodeError, csv.Error):
        parser.error('文件不可读或 UTF-8 CSV 格式无效。')
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(draft, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
