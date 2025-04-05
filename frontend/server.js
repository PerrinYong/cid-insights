const express = require('express');
const path = require('path');
const fs = require('fs');
const app = express();
const port = process.env.PORT || 3000;

// 静态文件服务
app.use(express.static(path.join(__dirname, 'dist')));

// 简单的API代理，从data目录读取JSON文件
app.get('/api/latest/stats/:file', (req, res) => {
  const filePath = path.join(__dirname, '..', 'data', 'latest', 'stats', req.params.file);
  
  if (fs.existsSync(filePath)) {
    try {
      const data = fs.readFileSync(filePath, 'utf8');
      res.json(JSON.parse(data));
    } catch (error) {
      res.status(500).json({ error: 'Failed to read file' });
    }
  } else {
    res.status(404).json({ error: 'File not found' });
  }
});

// 处理CSV文件
app.get('/api/latest/analysis/:file', (req, res) => {
  const filePath = path.join(__dirname, '..', 'data', 'latest', 'analysis', req.params.file);
  
  if (fs.existsSync(filePath)) {
    try {
      const data = fs.readFileSync(filePath, 'utf8');
      res.send(data);
    } catch (error) {
      res.status(500).json({ error: 'Failed to read file' });
    }
  } else {
    res.status(404).json({ error: 'File not found' });
  }
});

// 所有其他请求都返回index.html (SPA路由)
app.get('*', (req, res) => {
  res.sendFile(path.join(__dirname, 'dist', 'index.html'));
});

app.listen(port, () => {
  console.log(`Server running at http://localhost:${port}`);
}); 