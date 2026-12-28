const {test}=require('node:test')
const assert=require('node:assert/strict')
const code=require('node:fs').readFileSync('aquaintel/ui.html','utf8').split('<script>')[1].split('</script>')[0]
const {inPlace,placeOptions}=new Function(code.slice(code.indexOf('const areasOf='),code.indexOf('let placeKey='))+';return {inPlace,placeOptions}')()
const row=(...areas)=>({facts:{areas}})
const rows=[row('TP.HCM/Quận 12'),row('TP.HCM/Quận 2','Bình Dương/Dĩ An'),row('TP.HCM'),row('Huế'),{facts:{areas:[]},group_area:'TP.HCM'},row()]
test('a province finds its districts, and silent posts stay apart',()=>{
 const count=place=>rows.filter(r=>inPlace(r,place)).length
 assert.deepEqual(['','TP.HCM','TP.HCM/Quận 2','Bình Dương','-','~TP.HCM'].map(count),[6,3,1,1,2,1])
})
test('the menu groups districts by province with counts',()=>{
 const menu=placeOptions(rows,'')
 assert.deepEqual(menu.map(g=>g.label),['TP.HCM','Bình Dương','Tỉnh khác','Bài không ghi khu vực'])
 assert.deepEqual(menu[0].options.map(o=>o.text),['Cả TP.HCM (3)','Quận 2 (1)','Quận 12 (1)'])
 assert.deepEqual(menu[3].options.map(o=>o.key),['-','~TP.HCM'])
 assert.equal(placeOptions([],'Hà Nội/Hà Đông')[0].options[1].text,'Hà Đông (0)')
})
