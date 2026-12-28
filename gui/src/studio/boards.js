// 棋盘、线色和棋子材质保持一组。用户单独选择棋子材质时，沿用自己的配色选择。
export const boards = {
  mist: {
    name: '烟雨江南',
    base: ['#faf6df', '#f2efd9', '#c7dcd1'],
    ink: '#38564e',
    wash: '#24584f',
    disc: 'porcelain',
    red: '#b32920',
    black: '#193837',
  },
  night: {
    name: '玄金夜阑',
    base: ['#223148', '#152334', '#0d1523'],
    ink: '#ebc994',
    wash: '#d4ae69',
    disc: 'onyx',
    red: '#b12317',
    black: '#ffe2a1',
    dark: true,
  },
  rose: {
    name: '紫檀嵌铜',
    base: ['#8d4734', '#713426', '#4d201d'],
    ink: '#ffdc98',
    wash: '#f0bd75',
    disc: 'amber',
    red: '#a01f12',
    black: '#32190e',
    dark: true,
  },
  blue: {
    name: '霁蓝潮生',
    base: ['#f4faf9', '#e4f0f4', '#c8deed'],
    ink: '#245582',
    wash: '#165787',
    disc: 'ice',
    red: '#b72033',
    black: '#12457c',
  },
  bloom: {
    name: '桃花春信',
    base: ['#fff2e2', '#fbe8dd', '#f5cfc2'],
    ink: '#7b4640',
    wash: '#a23b42',
    disc: 'shell',
    red: '#b41934',
    black: '#402333',
  },
  maple: {
    name: '暖枫木',
    base: ['#f8dbab', '#f2cb90', '#e7b976'],
    ink: '#75491d',
    disc: 'wood',
  },
  jade: {
    name: '青玉',
    base: ['#225e54', '#174a43', '#0c3835'],
    ink: '#bfd7bc',
    disc: 'porcelain',
    dark: true,
  },
  paper: {
    name: '素笺',
    base: ['#faf7ee', '#f1ecdf', '#e9e3d6'],
    ink: '#48473f',
    disc: 'paper',
  },
}
export const boardOf = (id) =>
  Object.hasOwn(boards, id) ? boards[id] : boards.maple
export const glaze = {
  amber: ['#fff5ce', '#f6cd86', '#b66c33'],
  ice: ['#ffffff', '#ecf8ff', '#9abedc'],
  shell: ['#fffefa', '#fff3e8', '#daae9c'],
  onyx: ['#445263', '#19232f', '#090f17'],
}
