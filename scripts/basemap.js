// Projects points and outlines for a North Carolina map (975 x 420 units). stdin: [[lon,lat],...]
const d3 = require('d3-geo'), t = require('topojson-client'), us = require('us-atlas/counties-10m.json'), fs = require('fs');
const [, , out, scale] = process.argv, S = +scale, W = 975, H = 420;
const nc = t.feature(us, us.objects.states).features.find(f => f.id === '37');
const p = d3.geoConicConformal().parallels([34.33, 36.17]).rotate([79, 0]).fitExtent([[25, 40], [W - 25, H - 30]], nc);
const near = g => ({ type: 'GeometryCollection', geometries: g.geometries.filter(x => ['37', '45', '51', '47', '13', '21', '54'].includes(String(x.id).padStart(5, '0').slice(0, 2)) || ['37', '45', '51', '47', '13', '21', '54'].includes(x.id)) });
const flat = l => l.map(p).flatMap(([x, y]) => [Math.round(x * S), Math.round(y * S)]);
const st = near(us.objects.states), ct = { type: 'GeometryCollection', geometries: us.objects.counties.geometries.filter(x => x.id.slice(0, 2) === '37') };
const polys = t.merge(us, st.geometries).coordinates.map(r => flat(r[0]));
fs.writeFileSync(out, JSON.stringify({ nation: polys, states: t.mesh(us, st, (a, b) => a !== b).coordinates.map(flat), counties: t.mesh(us, ct, (a, b) => a !== b).coordinates.map(flat) }));
process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map(c => p(c))));
