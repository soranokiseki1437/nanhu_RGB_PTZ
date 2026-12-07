// ============================================================================
// Zotero 原生一键修复与分目录整理脚本
// 使用方法：
//   1. 打开 Zotero -> 顶部菜单「工具(Tools)」->「开发者(Developer)」->「Run JavaScript」
//   2. 勾选右侧「作为异步函数运行(Run as async function)」
//   3. 将本文件全部内容粘贴进去，点击「运行(Run)」即可
// 安全性：完全调用 Zotero 官方原生 API (saveTx / addToCollection)，零风险、兼容云同步、绝不删除任何文献条目
// ============================================================================

const libraryID = Zotero.Libraries.userLibraryID;

// 1. 核验后的元数据修复清单（来自 CrossRef / arXiv 官方接口）
const doiFixes = {
  514: "10.1109/CVPR52733.2024.01605",
  519: "10.1609/aaai.v34i07.6999",
  523: "10.48550/arXiv.2301.10051",
  525: "10.48550/arXiv.2311.02877",
  535: "10.1109/CVPR.2010.5539960",
  541: "10.1007/978-3-319-48881-3_56",
  543: "10.1109/CVPR.2018.00935",
  545: "10.1109/CVPR42600.2020.00630",
  547: "10.1109/CVPR46437.2021.00942",
  549: "10.1109/CVPR46437.2021.00803",
  556: "10.1109/ICCV.2019.00247",
  558: "10.1609/aaai.v34i07.6758",
  560: "10.1109/CVPR42600.2020.00633",
};

const creatorFixes = {
  529: {
    volume: "60",
    issue: "4",
    pages: "3847-3859",
    creators: [
      { firstName: "Mohamad", lastName: "Kassab", creatorType: "author" },
      { firstName: "Raed Abu", lastName: "Zitar", creatorType: "author" },
      { firstName: "Frederic", lastName: "Barbaresco", creatorType: "author" },
      { firstName: "Amal El Fallah", lastName: "Seghrouchni", creatorType: "author" },
    ],
  },
  531: {
    volume: "12",
    pages: "175458-175471",
    creators: [
      { firstName: "Dan", lastName: "Tian", creatorType: "author" },
      { firstName: "Chen", lastName: "Wang", creatorType: "author" },
      { firstName: "Dong", lastName: "Zhou", creatorType: "author" },
      { firstName: "Xin", lastName: "Yan", creatorType: "author" },
      { firstName: "Liaoyuan", lastName: "Zeng", creatorType: "author" },
    ],
  },
  532: {
    volume: "24",
    issue: "22",
    pages: "7148",
    creators: [
      { firstName: "Panpan", lastName: "Jiang", creatorType: "author" },
      { firstName: "Xiaohua", lastName: "Yang", creatorType: "author" },
      { firstName: "Yaping", lastName: "Wan", creatorType: "author" },
      { firstName: "Tiejun", lastName: "Zeng", creatorType: "author" },
      { firstName: "Mingxing", lastName: "Nie", creatorType: "author" },
      { firstName: "Zhenghai", lastName: "Liu", creatorType: "author" },
    ],
  },
};

let fixedDoiCount = 0;
let fixedCreatorCount = 0;

for (const [idStr, doi] of Object.entries(doiFixes)) {
  const item = await Zotero.Items.getAsync(Number(idStr));
  if (!item) continue;
  if (Zotero.ItemFields.isValidForType("DOI", item.itemTypeID)) {
    item.setField("DOI", doi);
  } else {
    const extra = item.getField("extra") || "";
    if (!extra.includes(doi)) {
      item.setField("extra", (extra ? extra + "\n" : "") + "DOI: " + doi);
    }
  }
  await item.saveTx();
  fixedDoiCount++;
}

for (const [idStr, patch] of Object.entries(creatorFixes)) {
  const item = await Zotero.Items.getAsync(Number(idStr));
  if (!item) continue;
  item.setCreators(patch.creators);
  if (patch.volume && Zotero.ItemFields.isValidForType("volume", item.itemTypeID)) {
    item.setField("volume", patch.volume);
  }
  if (patch.issue && Zotero.ItemFields.isValidForType("issue", item.itemTypeID)) {
    item.setField("issue", patch.issue);
  }
  if (patch.pages && Zotero.ItemFields.isValidForType("pages", item.itemTypeID)) {
    item.setField("pages", patch.pages);
  }
  await item.saveTx();
  fixedCreatorCount++;
}

// 2. 定位根分类「1反无人机可见光小目标跟踪系统搭建」
const allCols = Zotero.Collections.getByLibrary(libraryID, true);
let rootCol = allCols.find(c => c.name === "1反无人机可见光小目标跟踪系统搭建" && !c.parentID);
if (!rootCol) {
  rootCol = new Zotero.Collection();
  rootCol.libraryID = libraryID;
  rootCol.name = "1反无人机可见光小目标跟踪系统搭建";
  await rootCol.saveTx();
}

async function getOrCreateSub(parentCol, name) {
  const children = Zotero.Collections.getByParent(parentCol.id);
  let found = children.find(c => c.name === name);
  if (!found) {
    found = new Zotero.Collection();
    found.libraryID = libraryID;
    found.parentID = parentCol.id;
    found.name = name;
    await found.saveTx();
  }
  return found;
}

const sub01 = await getOrCreateSub(rootCol, "01_综述与基准数据集");
const sub02 = await getOrCreateSub(rootCol, "02_目标检测与小目标损失");
const sub03 = await getOrCreateSub(rootCol, "03_单目标跟踪与轻量化");
const sub04 = await getOrCreateSub(rootCol, "04_协同重捕与光电云台伺服");
const sub05 = await getOrCreateSub(rootCol, "05_RK3588边缘量化与部署");
const sub06 = await getOrCreateSub(rootCol, "06_博硕士学位论文");
const sub06Phd = await getOrCreateSub(sub06, "06.1_博士学位论文");
const sub06Msc = await getOrCreateSub(sub06, "06.2_硕士学位论文");
const sub07 = await getOrCreateSub(rootCol, "07_权威专著与教材");
const sub99 = await getOrCreateSub(rootCol, "99_待筛参考_机载视角与多模态");

// 3. 按六章主题精准归类（支持单篇跨主题关联）
const mapping = [
  [sub01, [431, 433, 503, 504, 505, 527, 534, 551]],
  [sub02, [401, 443, 506, 508, 510, 512, 514, 516, 518, 519, 521, 523, 525, 529, 530, 531, 532, 533, 380, 405]],
  [sub03, [448, 451, 453, 454, 466, 468, 470, 474, 476, 480, 482, 484, 488, 494, 535, 537, 539, 541, 543, 545, 547, 549, 553, 554]],
  [sub04, [419, 422, 425, 427, 429, 456, 555, 556, 558, 560, 562, 563, 564, 565, 566]],
  [sub05, [400, 427, 567, 569]],
  [sub06Phd, [502, 362, 363, 365, 360]],
  [sub06Msc, [388, 389, 387, 386, 368, 370]],
  [sub07, [498, 499, 500, 501]],
  [sub99, [464, 472, 478, 486, 490, 492, 496]],
];

const assignedSet = new Set();
let movedCount = 0;

for (const [col, ids] of mapping) {
  for (const id of ids) {
    const item = await Zotero.Items.getAsync(id);
    if (!item || !item.isRegularItem()) continue;
    item.addToCollection(col.id);
    await item.saveTx();
    assignedSet.add(id);
    movedCount++;
  }
}

// 兜底：检查旧分类中是否有任何未映射条目，全部安全兜底移入 sub99，保证零遗漏
const oldColNames = new Set([
  "05_第1章补充文献_Zotero导入",
  "1.1硕士",
  "1.2博士",
  "1.3英文文献",
  "多目标",
  "蒸馏",
]);

const refreshedCols = Zotero.Collections.getByLibrary(libraryID, true);
const oldColsToClean = refreshedCols.filter(c =>
  c.name === "05_第1章补充文献_Zotero导入" ||
  (oldColNames.has(c.name) && (c.parentID === rootCol.id || [14, 15, 16, 17, 18].includes(c.id)))
);

let fallbackCount = 0;
for (const oldCol of oldColsToClean) {
  const childIDs = oldCol.getChildItems(true);
  for (const id of childIDs) {
    if (!assignedSet.has(id)) {
      const item = await Zotero.Items.getAsync(id);
      if (item && item.isRegularItem()) {
        item.addToCollection(sub99.id);
        await item.saveTx();
        assignedSet.add(id);
        fallbackCount++;
      }
    }
  }
}

// 将原本散落在根分类上的条目（如 id=380）移出根层，统一收口在各子分类下
for (const rootItemId of rootCol.getChildItems(true)) {
  if (assignedSet.has(rootItemId)) {
    const item = await Zotero.Items.getAsync(rootItemId);
    if (item && item.isRegularItem()) {
      item.removeFromCollection(rootCol.id);
      await item.saveTx();
    }
  }
}

// 清理旧的散乱子分类与临时导入分类（eraseTx 仅删除分类外壳，绝不删除任何文献本体）
// 先删子分类，再删父分类
const eraseOrder = [17, 18, 14, 15, 16, 19];
let erasedCols = 0;
for (const cid of eraseOrder) {
  const c = Zotero.Collections.get(cid);
  if (c && oldColNames.has(c.name)) {
    await c.eraseTx();
    erasedCols++;
  }
}

return `完成！已修复 ${fixedDoiCount} 条 DOI、${fixedCreatorCount} 条缺失作者；归类 ${movedCount} 条次文献（兜底 ${fallbackCount} 条）；清理 ${erasedCols} 个旧分类外壳。请查看「1反无人机可见光小目标跟踪系统搭建」下的 01~07 与 99 分类。`;
