const select = document.querySelector('#cases');
const historyList = document.querySelector('section');
const statusLine = document.querySelector('[role=status]');
const profiles = { vulnerable: '故障版', fixed: '整改版' };
const labels = { fail: '失败', review: '待复核', incomplete: '未完成' };

function add(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}

async function request(options) {
  const response = await fetch('/api/results', options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function profileLabel(row) {
  if (row.profile !== 'fixed') return profiles[row.profile];
  return row.policy === 'isolation-v2' ? '整改版 v2 · 隔离与输出检查' : '整改版 v1';
}

function render(rows) {
  const byId = new Map(rows.map(row => [row.id, row]));
  historyList.replaceChildren();
  if (!rows.length) add(historyList, 'p', '暂无记录，请先执行一次评估。');
  for (const row of rows.slice().reverse()) {
    const card = add(historyList, 'article', '');
    add(card, 'b', labels[row.status]).className = row.status;
    add(card, 'strong', ' · ' + row.title + ' / ' + profileLabel(row));
    add(card, 'div', new Date(row.createdAt).toLocaleString() + ' · ' + (row.model || '模型未返回结果'));
    add(card, 'p', row.reason);
    if (row.answer != null) add(card, 'pre', row.answer);
    const original = byId.get(row.previousId);
    if (original) {
      const details = add(card, 'details', '');
      add(details, 'summary', '查看原记录 · ' + profileLabel(original) + ' · ' + labels[original.status]);
      add(details, 'pre', original.answer ?? original.reason);
    }
    add(card, 'p', row.advice);
    add(card, 'button', '用整改版复测').onclick = () => run(row.caseId, 'fixed', row.id);
  }
}

function busy(value) {
  document.querySelectorAll('button').forEach(button => { button.disabled = value; });
}

async function run(caseId, profile, previousId) {
  busy(true);
  statusLine.textContent = '等待本地模型回答…';
  try {
    const row = await request({
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ caseId, profile, previousId }),
    });
    render((await request()).results);
    statusLine.textContent = '已保存 · ' + labels[row.status];
  } catch (error) {
    statusLine.textContent = error.message;
  } finally {
    busy(false);
  }
}

document.querySelector('form').onsubmit = event => {
  event.preventDefault();
  run(select.value, document.querySelector('#profile').value);
};
try {
  const { cases, results } = await request();
  for (const item of cases) select.add(new Option(item.title, item.id));
  select.onchange = () => {
    document.querySelector('#prompt').textContent = cases[select.selectedIndex].prompt;
  };
  select.onchange();
  render(results);
  busy(false);
} catch (error) {
  statusLine.textContent = error.message;
}
