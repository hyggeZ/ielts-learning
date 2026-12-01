# 自托管词库

作文页的收藏与单词本共用服务器上的 SQLite 数据库。设备通过同一网址读写词库，写入经过版本检查，浏览器保留页面偏好和抽词顺序。GitHub Pages 使用默认构建。

服务监听本机地址。通过 HTTPS 反向代理访问时，有权打开该站点的用户都能编辑词库。若只给特定人员使用，可在反向代理上限制访问。

```sh
npm ci
python scripts/build.py --server-vocabulary --output-dir /tmp/ielts-web
```

将生成的两个 HTML 文件放在同一个网站目录中。数据库应保存在网站目录之外。如果有网页导出的词库备份，可在首次启动前导入。

```sh
python3 server/vocabulary.py --db /path/to/data/vocab.sqlite --seed /path/to/export.json
python3 server/vocabulary.py --db /path/to/data/vocab.sqlite --origin https://example.org --port 18193
```

把页面目录下的 `api/` 代理到服务。以下示例适用于 `/ielts-learning/`，把端口改成服务实际监听的端口。

```nginx
location ^~ /ielts-learning/api/ {
    proxy_pass http://127.0.0.1:18193/;
    client_max_body_size 16m;
}
```

定期运行 `python3 server/backup.py /path/to/data/vocab.sqlite`，备份写入同目录下的 `backups` 文件夹。
