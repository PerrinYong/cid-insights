# template-generator.html 关键源码

```javascript
function generateTemplate() {
  const role = roleEl.value;
  const scenario = clean(scenarioEl.value, "把一个重复任务做成 AI 工作流");
  const materials = clean(materialsEl.value, "原始材料、目标读者、参考样例、约束条件");
  const output = outputEl.value;
  const frequency = frequencyEl.value;

  const result = [
    `# ${scenario}：AI 工作流模板`,
    "",
    `适用角色：${role}`,
    `发生频率：${frequency}`,
    `输入材料：${materials}`,
    `目标输出：${output}`
  ];
}

document.getElementById("generate").addEventListener("click", generateTemplate);
[roleEl, scenarioEl, materialsEl, outputEl, frequencyEl].forEach((el) => {
  el.addEventListener("input", generateTemplate);
  el.addEventListener("change", generateTemplate);
});
```

该公开页面源码使用浏览器端 JavaScript 根据表单值和固定字符串组装结果。
