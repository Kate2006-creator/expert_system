const dialog = document.getElementById('graph-dialog');
const tabs = document.querySelectorAll('[data-body]');
const panels = document.querySelectorAll('[data-panel]');
const graphs = document.querySelectorAll('[data-graph]');

document.getElementById('open-graph').addEventListener('click', () => dialog.showModal());

for (const tab of tabs) {
  tab.addEventListener('click', () => {
    for (const item of tabs) {
      item.classList.toggle('active', item === tab);
      item.setAttribute('aria-pressed', String(item === tab));
    }
    for (const panel of panels) panel.hidden = panel.dataset.panel !== tab.dataset.body;
    for (const graph of graphs) graph.hidden = graph.dataset.graph !== tab.dataset.body;
  });
}
