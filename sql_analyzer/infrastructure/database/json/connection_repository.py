import json
import os


class JsonConnectionRepository:
    def __init__(self, file_name) -> None:
        self._file_name = file_name
        if not os.path.exists(file_name):
            with open(file_name, 'wb') as f:
                f.write(json.dumps({'connections': {}}).encode())

    def _read(self) -> dict:
        with open(self._file_name, 'rb') as f:
            return json.loads(f.read())

    def _write(self, data: dict) -> None:
        with open(self._file_name, 'wb') as f:
            f.write(json.dumps(data).encode())

    def create(self, name: str, url: str) -> None:
        data = self._read()
        data['connections'][name] = {'name': name, 'url': url}
        data = self._write(data)
