"""Run the teaching notebook against a small synthetic time series on CI."""
import csv
import io
import json
import os
from pathlib import Path
import tempfile
import zipfile
from datetime import datetime, timedelta

os.environ['MPLBACKEND'] = 'Agg'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
os.environ['TF_NUM_INTRAOP_THREADS'] = '1'
os.environ['TF_NUM_INTEROP_THREADS'] = '1'

notebook = json.loads(Path('deep-learning/content/assignments/household-power.ipynb').read_text())
with tempfile.TemporaryDirectory() as directory:
    zip_path = Path(directory) / 'synthetic.zip'
    text = io.StringIO(newline='')
    writer = csv.writer(text, delimiter=';')
    writer.writerow(['Date', 'Time', 'Global_active_power', 'Global_reactive_power',
                     'Voltage', 'Global_intensity', 'Sub_metering_1', 'Sub_metering_2', 'Sub_metering_3'])
    start = datetime(2010, 1, 1)
    for minute in range(14 * 24 * 60):
        moment = start + timedelta(minutes=minute)
        power = '?' if 7 * 24 * 60 <= minute < 7 * 24 * 60 + 60 else str(0.4 + (minute % 1440) / 1440)
        writer.writerow([moment.strftime('%d/%m/%Y'), moment.strftime('%H:%M:%S'), power, '0', '230', '1', '0', '0', '0'])
    with zipfile.ZipFile(zip_path, 'w') as archive:
        archive.writestr('household_power_consumption.txt', text.getvalue())
    scope = {}
    for cell in notebook['cells']:
        if cell['cell_type'] != 'code':
            continue
        source = ''.join(cell['source'])
        source = source.replace("'/content/individual+household+electric+power+consumption.zip'", repr(str(zip_path)))
        source = source.replace('epochs=40, batch_size=64', 'epochs=1, batch_size=64')
        exec(compile(source, 'household-power.ipynb', 'exec'), scope)
    assert scope['hourly'].isna().sum() == 1
    assert scope['X_train'].shape[1:] == (24, 1)
    assert set(scope['models']) == {'LSTM', 'GRU'}
    assert set(scope['predictions']) == {'Persistence', 'LSTM', 'GRU'}
    assert all(len(value) == len(scope['truth']) for value in scope['predictions'].values())
    print('Synthetic notebook smoke passed; real dataset results were not measured.')
