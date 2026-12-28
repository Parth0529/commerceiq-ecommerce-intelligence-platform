import {spawn, spawnSync} from 'node:child_process';
import {existsSync,readFileSync} from 'node:fs';
import {setTimeout as sleep} from 'node:timers/promises';
import {loadConfigFromFile} from '@neon/config';
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';

const windows=process.platform==='win32';
const venv=windows?'.venv/Scripts/python.exe':'.venv/bin/python';
const python=existsSync(venv)?venv:(windows?'python':'python3');
const url='http://127.0.0.1:8503';
const task=process.argv[2];
function run(args,env=process.env){
  const r=spawnSync(python,['-m',...args],{stdio:'inherit',env});
  if(r.error) throw r.error;
  if(r.status!==0) throw new Error(args[0]+' failed');
}
async function verify(){
  run(['commerceiq.cloud','verify']);
  const path=process.env.COMMERCEIQ_BROWSER_PATH;
  const browser=await chromium.launch(path?{executablePath:path}: {channel:windows?'msedge':'chrome'});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:920},acceptDownloads:true});
    await page.goto(url,{waitUntil:'domcontentloaded'});
    await page.getByText('89,860',{exact:true}).or(page.getByText(/Source unavailable/)).first().waitFor({timeout:240000});
    assert(await page.getByText('89,860',{exact:true}).first().isVisible(),'Dashboard failed to read Postgres');
    for(const label of ['PostgreSQL · 15 min cache','Object Storage · verified Excel report','R$ 12.34M']){
      await page.getByText(label,{exact:true}).first().waitFor({timeout:60000});
    }
    console.log('Dashboard PASS | 89,860 orders | R$ 12.34M | PostgreSQL + Object Storage');
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByText('Full report · Excel',{exact:true}).first().click()]);
    assert(readFileSync(await download.path()).equals(readFileSync('reports/CommerceIQ.xlsx')));
    console.log('Browser download PASS | CommerceIQ.xlsx byte-for-byte match');
  }finally{await browser.close();}
}
if(task==='build'){
  const {config}=await loadConfigFromFile({path:'neon.ts'});
  assert.equal(config.buckets.uploads.access,'private');
  const env={...process.env,COMMERCEIQ_OFFLINE:'1'};
  for(const k of ['COMMERCEIQ_DATABASE_URL','COMMERCEIQ_TEST_WRITER','COMMERCEIQ_TRANSPORT']) delete env[k];
  run(['compileall','-q','app.py','commerceiq'],env);
  run(['ruff','check','app.py','commerceiq','tests'],env);
  run(['pytest','-q','--ignore=tests/test_database.py'],env);
  console.log('Build PASS | Neon config, Python compilation, lint and offline tests');
}else if(task==='provision')run(['commerceiq.cloud','provision']);
else if(task==='verify')await verify();
else if(task==='start'||task==='live'){
  const child=spawn(python,['-m','streamlit','run','app.py','--server.headless=true','--server.address=127.0.0.1','--server.port=8503'],{stdio:'inherit'});
  process.on('SIGINT',()=>child.kill());
  try{
    let ready=false;
    for(let i=0;i<100;i++){
      await sleep(400);
      if(child.exitCode!==null)break;
      try{if((await fetch(url+'/_stcore/health')).ok){ready=true;break;}}catch{}
    }
    if(!ready)throw new Error('Streamlit failed to start on 8503');
    if(task==='live')await verify();
    if(!process.argv.includes('--once')){
      console.log('Open '+url+' | Ctrl+C to stop');
      await new Promise(resolve=>child.once('exit',resolve));
    }
  }finally{child.kill();}
}else throw new Error('Unknown task');
