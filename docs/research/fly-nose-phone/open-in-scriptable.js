// Run in the Scriptable app on iOS. Select the team's standalone circuit replay.
const paths = await DocumentPicker.open(["public.html"]);
if (paths.length === 1) {
  const page = new WebView();
  await page.loadHTML(FileManager.local().readString(paths[0]));
  await page.present(true);
  const saved = await page.evaluateJavaScript(
    'typeof receipt !== "undefined" && receipt ? JSON.stringify(receipt, null, 2) : null'
  );
  if (saved) {
    await DocumentPicker.exportString(saved, "fly-nose-device-run.json");
  }
}
Script.complete();
