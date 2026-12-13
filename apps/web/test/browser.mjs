import {chromium} from '@playwright/test';
import fs from 'node:fs';
const env=fs.readFileSync('/tmp/seishaber-review.env','utf8');
const password=env.match(/^TEST_PASSWORD=(.*)$/m)?.[1].replace(/^['"]|['"]$/g,'');
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage();
const errors=[];page.on('pageerror',e=>errors.push(e.message));
await page.goto('http://127.0.0.1:5173');
await page.getByRole('heading',{name:'Çalışma alanına giriş'}).waitFor();
for(const [w,h] of [[1920,1080],[1440,900],[1280,800],[768,1024],[390,844]]){await page.setViewportSize({width:w,height:h});await page.screenshot({path:`screenshots/login-${w}.png`});}
await page.getByLabel('E-posta',{exact:true}).fill('admin@test.invalid');await page.getByLabel('Parola',{exact:true}).fill(password);await page.getByRole('button',{name:'Giriş yap',exact:true}).click();await page.getByRole('navigation',{includeHidden:true}).waitFor({state:'attached'});
for(const [w,h] of [[1920,1080],[1440,900],[1280,800],[768,1024],[390,844]]){await page.setViewportSize({width:w,height:h});await page.screenshot({path:`screenshots/news-${w}.png`});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error(`Overflow at ${w}`);}
await page.setViewportSize({width:1440,height:900});await page.locator('.row').first().click();await page.getByRole('dialog').waitFor();await page.screenshot({path:'screenshots/news-detail-1440.png'});await page.keyboard.press('Escape');
for(const [route,name] of [['/summaries','summaries'],['/sources','sources'],['/users','users'],['/activity','activity'],['/settings','settings']]){await page.goto('http://127.0.0.1:5173'+route);await page.getByRole('navigation',{includeHidden:true}).waitFor();await page.waitForTimeout(400);await page.screenshot({path:`screenshots/${name}-1440.png`});}
await page.goto('http://127.0.0.1:5173/users');await page.getByRole('button',{name:'Ekle',exact:true}).click();await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape');if(await page.getByRole('dialog').count())throw Error('Escape did not close dialog');
await browser.close();if(errors.length)throw Error(errors.join('\n'));console.log('PASS browser login, 5 viewports, admin pages, overflow and dialog Escape');
