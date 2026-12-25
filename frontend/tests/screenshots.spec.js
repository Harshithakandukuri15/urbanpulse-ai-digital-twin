import {test,expect} from "@playwright/test";
import path from "node:path";

const modules=[
  ["Overview","01-overview"],
  ["Geospatial Intelligence","02-geospatial"],
  ["Transport Network","03-network"],
  ["AI Forecasting","04-forecasting"],
  ["Disruption Simulator","05-simulation"],
  ["Model Evaluation","06-evaluation"],
  ["System Monitoring","07-monitoring"]
];

test("Capture seven dashboard modules",async({browser})=>{
  const context=await browser.newContext({
    viewport:{width:1920,height:1080},
    deviceScaleFactor:2
  });

  const page=await context.newPage();

  await page.goto("/");

  await expect(page.locator(".metric").first())
    .toBeVisible({timeout:20000});

  for(const [name,file] of modules){
    await page.getByRole("button",{
      name,exact:true
    }).click();

    await expect(page.getByRole("heading",{
      name,exact:true
    })).toBeVisible();

    await expect(page.getByRole("alert")).toHaveCount(0);

    await page.waitForTimeout(1200);

    await page.screenshot({
      path:path.resolve(
        "../docs/screenshots",`${file}.png`
      ),
      fullPage:true,
      animations:"disabled"
    });
  }

  await context.close();
});
