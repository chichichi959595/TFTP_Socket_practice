#!/bin/bash
# 自動測試 TFTP server：從 notebook 抽出程式碼 → 啟動 server → 下載 → 上傳 → 比對 → 關 server
# 用法：bash test/run_test.sh
cd "$(dirname "$0")"

# 1. 從 notebook 抽出所有 code cell 組成 server.py（每次都重抽，notebook 改了直接測）
python3 -c "
import json
nb = json.load(open('../TFTP_Socket_Server.ipynb'))
open('server.py', 'w').write('\n\n'.join(''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code'))
"

# 2. 產生 >32MB 的測試檔（每行有行號，順序錯了比對得出來）
if [ ! -f original_verybigfile.txt ]; then
python3 -c "
with open('original_verybigfile.txt', 'w') as f:
    i = 0
    while f.tell() < 40 * 1024 * 1024:
        f.write(f'line {i:08d} the quick brown fox jumps over the lazy dog\n'); i += 1
"
fi

# 3. port 6699 被占用就停止（通常是 Jupyter kernel 還在跑 server）
if lsof -nP -iUDP:6699 >/dev/null; then
    echo "port 6699 被占用，請先 Restart Kernel 或 kill 該程式："; lsof -nP -iUDP:6699; exit 1
fi

mkdir -p server_dir client_dir
rm -f server_dir/* client_dir/*
cp original_verybigfile.txt server_dir/verybigfile.txt

(cd server_dir && exec python3 -u ../server.py > ../server.log 2>&1) &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null' EXIT
sleep 1

echo "== 1. 下載 (RRQ)"
python3 client.py get client_dir/verybigfile.txt
cmp original_verybigfile.txt client_dir/verybigfile.txt && echo "下載檔案一致 ✅"

echo "== 2. 上傳 (WRQ)"
rm server_dir/verybigfile.txt
python3 client.py put original_verybigfile.txt
sleep 0.5
cmp original_verybigfile.txt server_dir/verybigfile.txt && echo "上傳檔案一致 ✅"

echo "== 3. 下載不存在的檔案 (應收到 ERROR)"
python3 client.py get client_dir/nofile.txt nofile.txt

echo "== server log"; cat server.log
