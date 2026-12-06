// Run in either Node or the WebKitGTK JavaScriptCore shell from this directory.
const inNode = typeof require === "function";
const html = inNode
  ? require("node:fs").readFileSync(require("node:path").join(__dirname, "fly-nose-phone.html"), "utf8")
  : read("fly-nose-phone.html");
const data = JSON.parse(html.match(/id="pack">([\s\S]*?)<\/script>/)[1]);
const code = html.match(/id="engine">([\s\S]*?)<\/script>/)[1];
const actual = new Function("data", code + "\nreturn buildEngine(data).evaluate();")(data);
const log = inNode ? console.log : print;
for (const row of actual) log(row.name, row.count, row.score.toFixed(6), row.mismatches, row.scoreError.toExponential(2));
if (actual.some(r => r.mismatches || !(r.scoreError <= 1e-5))) throw Error("Python reference mismatch");
