import {test,expect} from "@playwright/test";

const pages=[
  "Overview",
  "Geospatial Intelligence",
  "Transport Network",
  "AI Forecasting",
  "Disruption Simulator",
  "Model Evaluation",
  "System Monitoring"
];

for(const name of pages){
  test(`Module: ${name}`,async({page})=>{
    await page.goto("/");
    await expect(
      page.getByText("Loading analytics...")
    ).toHaveCount(0,{timeout:15000});

    await page.getByRole("button",{name,exact:true}).click();
    await expect(page.getByRole("heading",{
      name,exact:true
    })).toBeVisible();

    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(page.locator(".panel").first()).toBeVisible();
  });
}

test("Scenario selection",async({page})=>{
  await page.goto("/");
  await page.getByRole("button",{
    name:"Disruption Simulator"
  }).click();

  await page.locator("select").selectOption("5");
  await expect(page.locator("select")).toHaveValue("5");
  await expect(page.getByText("Removed edges")).toBeVisible();
});

test("Report download",async({page})=>{
  await page.goto("/");
  const button=page.getByRole("button",{name:"Export report"});
  await expect(button).toBeEnabled();

  const download=page.waitForEvent("download");
  await button.click();

  expect((await download).suggestedFilename())
    .toBe("urbanpulse-overview.json");
});

test("Mobile dashboard",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto("/");
  await expect(page.getByRole("heading",{
    name:"Overview",exact:true
  })).toBeVisible();

  await expect(page.locator(".metric").first()).toBeVisible();

  const fits=await page.evaluate(
    ()=>document.documentElement.scrollWidth<=window.innerWidth+2
  );

  expect(fits).toBeTruthy();
});
