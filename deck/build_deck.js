// Phase 4 adaptation of the Phase 3 AU Voice Assist PptxGenJS builder.
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("node:fs");
const { PNG } = require("pngjs");
const JSZip = require("jszip");
process.chdir(__dirname);
const OUT = path.resolve(__dirname, "AU-Voice-Assist.pptx");

// AU-inspired palette: deep purple dominant, orange accent
const THEME = {
  name: "AU Voice Assist",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F1A24", lt1: "FFFFFF", dk2: "2B0F45", lt2: "F4EFF9",
    accent1: "F37021", accent2: "5B2A86", accent3: "1E8A5A", accent4: "C93A3A",
    accent5: "6E6879", accent6: "E3D7EE", hlink: "FFD1AE", folHlink: "E3D7EE",
  },
};
const DARK_BG = "1A0A2A";

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "AU Voice Assist | Multilingual inbound banking";
  pres.author = "Yash Kumar Vaibhav";
  const {dk1:ink,dk2:purple,lt1:white,lt2:pale,accent1:orange,accent2:violet,accent5:grey,accent6:lav}=THEME.colors
  const T=(s,text,o)=>s.addText(text,{margin:0,valign:'middle',color:ink,fontSize:20,paraSpaceAfter:0,...o})
  const label=(s,t,x,y,w,h,size=20,color=ink,bold=false,opts={})=>
    T(s,t,{x,y,w,h,fontSize:size,color,bold,...opts})
  pres.defineSlideMaster({title:'CONTENT',background:{color:white},objects:[
    {text:{text:'AU Voice Assist     /     SIMULATED bank, verification and queues',options:{
      x:.6,y:7,w:5.1,h:.3,fontSize:11,color:grey,margin:0}}}
  ],slideNumber:{x:12.15,y:7,w:.55,h:.3,fontSize:11,color:grey,align:'right',margin:0}})
  pres.defineSlideMaster({title:'DARK',background:{color:DARK_BG},objects:[]})
  const A='docs/ARCHITECTURE.md', E='docs/EVALUATION.md', R='README.md', D='docs/reports/'
  const phoneSource=D+'06a-production-local.md, Browser run. Local Playwright capture at 62cdd2b with fake speech.'
  const notes=(s,script,sources)=>s.addNotes('Notes\n'+script+'\n\n\nSources\n'+sources.join('\n'))
  function page(k,title,foot,script,...sources){
    const s=pres.addSlide({masterName:'CONTENT'})
    label(s,k.toUpperCase(),.6,.2,12,.3,13,'AD4408',true,{charSpacing:2})
    label(s,title,.58,.52,12.2,.64,33,purple,true,{objectName:'Title'})
    label(s,foot,5.75,7,6.2,.3,11,grey,false,{italic:true,align:'right'})
    notes(s,script,sources)
    return s
  }
  function point(s,x,y,w,heading,body,size=19){
    label(s,heading,x,y,w,.41,22,violet,true,{objectName:'Panel heading'})
    label(s,body,x,y+.49,w,1.04,size,ink,false,{valign:'top'})
  }
  function table(s,rows,x,y,widths,height,numeric=[],size=18){
    s.addTable(rows.map((row,i)=>row.map((text,j)=>({text,options:{
      align:numeric.includes(j)?'right':'left',bold:!i||!j,color:i?(!j?purple:ink):white,
      fill:i?(i%2?pale:white):purple}}))),{x,y,w:widths.reduce((a,b)=>a+b),colW:widths,
      rowH:height,margin:[.07,.14,.07,.14],fontSize:size,border:{type:'none'},
      valign:'middle',autoPage:false,paraSpaceAfter:0})
  }
  function pic(s,name,x,y,w,h,phone=false){
    const diagram=['flow','retrieval'].includes(name)
    const file=(diagram?'assets/':'../docs/reports/08b-screens/')+name+'.png'
    const raw=PNG.sync.read(fs.readFileSync(file))
    if(!diagram&&(raw.width!==1600||raw.height!==900))throw Error(file)
    // Keep the entire device, including the SIMULATED label, at original aspect ratio.
    const crops={queue:[418,154,992,568],analytics:[366,279,328,509]}
    const crop=phone?[340,125,344,710]:crops[name]
    let img=crop?new PNG({width:crop[2],height:crop[3]}):raw
    if(crop) PNG.bitblt(raw,img,...crop,0,0)
    // Keep the complete list of reasons and languages. Omit the bars and counts
    // together so a partial bar cannot be mistaken for a quantitative comparison.
    if(name==='analytics'){
      const list=new PNG({width:img.width,height:382})
      list.data.fill(255)
      PNG.bitblt(img,list,0,0,img.width,38,0,0)
      for(let i=0;i<7;i++) PNG.bitblt(img,list,0,42+67*i,img.width,32,0,45+50*i)
      img=list
    }
    const scale=Math.min(w/img.width,h/img.height),iw=img.width*scale,ih=img.height*scale
    s.addImage({data:'data:image/png;base64,'+PNG.sync.write(img).toString('base64'),
      x:x+(w-iw)/2,y:y+(h-ih)/2,w:iw,h:ih,altText:name})
  }
  const repo='https://github.com/yashkumarvaibhav/bharatvoice'
  const demo='https://bharatvoice.yashkumarvaibhav.in'
  const link=(s,url,x,y,w,size)=>label(s,url,x,y,w,.41,size,'FFD1AE',false,
    {hyperlink:{url},underline:true})
  let s=pres.addSlide({masterName:'DARK'})
  label(s,'AUREKA    /    USE CASE 3',.78,1.12,11,.4,16,orange,true,{charSpacing:3})
  label(s,'AU Voice Assist | Multilingual inbound banking',.73,2,11.95,2.28,54,white,true,{objectName:'Title'})
  label(s,'Yash Kumar Vaibhav · IIIT Delhi · team GitBooster',.79,5.24,12,.5,23,lav)
  link(s,repo,.79,5.81,10,16)
  label(s,'SIMULATED banking, identity verification and team queues',.79,6.55,12,.4,15,lav)
  notes(s,'I’m Yash Kumar Vaibhav from IIIT Delhi. I built AU Voice Assist so callers can ask about a deposit or report a lost card in their preferred language. This demo uses synthetic data and a simulated bank.',[R+' — In 30 seconds and Disclosures'])

  s=page('UC3 challenge','What can a caller do before verification?','AU Voice Assist, Demo journeys and Verification and authority',
    'A caller can start with a general question and then ask about their own money. The assistant has to recognise when that boundary changes. A card block goes one step further because the caller must confirm the exact change.',
    R+' — Demo journeys',A+' — Verification and authority, Teams and audit')
  label(s,'A public question needs evidence. A personal request needs proof of identity.',.61,1.34,12.1,.65,23,violet)
  table(s,[['Caller’s request','How the assistant responds'],
    ['Compare deposits in English','It cites the terms for savings and fixed deposits without asking for verification.'],
    ['Check a balance in Hindi','It verifies the caller by keypad, then lets them choose a masked account in English.'],
    ['Report a lost card in Hinglish','It clarifies the card type and reads back the effect of a debit block before asking for confirmation.'],
    ['Dispute a payment','It sends a short summary to the Disputes queue and checks whether the team received it.']
  ],.6,2.3,[4.52,7.6],.84)

  s=page('Browser walkthrough','A permanent debit card block on the softphone','Local Playwright captures with fake speech',
    'These screens show a local rehearsal with a fixed speech request. The microphone pauses while the caller uses the keypad. The caller then sees which card will change and what will stop working. The final screen appears after the simulated bank confirms the block.',phoneSource,A+' — Verification and authority')
  ;['idle','call','keypad','confirm','answer'].forEach((name,i)=>{
    const x=.51+i*2.48
    pic(s,name,x,1.35,2.36,4.73,true)
    label(s,['Start call','Listening','Verification','Confirmation','Bank result'][i],x,6.15,2.36,.44,18,purple,true,{align:'center'})
  })

  s=page('Call flow','How a browser call reaches the bank','AU Voice Assist architecture, Call flow',
    'The browser sends audio over a secure WebSocket. The call service keeps track of the language and any pending request. Public questions go through evidence checks, while bank operations go through the control policy. The service reads protected results aloud locally.',A+' — Call flow and Deployment and limits')
  pic(s,'flow',.56,1.22,12.21,5.58)

  s=page('Control layer','Only the control service can authorise a change','AU Voice Assist architecture, Verification and authority',
    'The dialogue model can propose a request, but it cannot call the bank. Only the verifier checks the keypad entry. If the caller changes the request, the old confirmation expires. After a timeout, control checks the original request and leaves an uncertain result pending.',A+' — Verification and authority, Teams and audit',phoneSource)
  pic(s,'confirm',.65,1.31,2.72,5.51,true)
  point(s,3.88,1.5,8.55,'What the dialogue model never sees','Keypad digits, signed proofs, bank records and balances stay outside the model. The microphone pauses during keypad entry.')
  point(s,3.88,3.26,8.55,'What the caller confirms','Control checks ownership and allowed fields. A separate, single-use confirmation binds the caller, call, action and card until expiry.')
  point(s,3.88,5.03,8.55,'What the audit records','The append-only log links policy decisions and bank results to the call. Only a verified result allows the assistant to report success.')

  s=page('Product knowledge','How the assistant checks a product answer','AU Voice Assist architecture, Retrieval and answers',
    'For each part of a question, the system combines keyword matches with passages that are similar in meaning. Luna drafts a structured answer, with Ember as a fallback. A tariff lookup checks the applicable row, and code checks the draft against its sources. If evidence is missing, the assistant can clarify or offer a handoff.',A+' — Retrieval and answers',R+' — Disclosures')
  pic(s,'retrieval',.44,1.26,7.03,5.55)
  point(s,7.77,1.4,4.98,'Hybrid retrieval','For needs outside the recommendation catalogue, search combines keywords, vector matches and tariffs.',18)
  point(s,7.77,3.2,4.98,'Tariff executor','Code matches the caller’s conditions to published rows in the dated rates sheet.',18)
  point(s,7.77,5.03,4.98,'Evidence checks','Code checks quoted passages, numbers and scope. Citations include the section or page and date where available.',18)
  s=page('Multilingual speech','Callers can choose from 11 languages','AU Voice Assist, Regional pilot and accessibility',
    'English, Hindi and Hinglish use the original dialogue path. The regional adapter keeps protected results local. The pilot covered Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil and Telugu. The pilot found 0 wrong figures. Regional typed p50 ranged from 4.7–8.0 s. Speech tests used synthetic audio only. The Hinglish sample did not demonstrate a slowdown.',A+' — Language selection and speech',D+'10a-languages.md',D+'10b-accessibility.md')
  label(s,'Gnani recognises speech and speaks public replies in all 11 languages. OpenAI provides backup.',.6,1.29,12.15,.62,20,violet)
  label(s,'English, Hindi and Hinglish plus\nBengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil and Telugu',.6,2.03,12.12,.8,21,purple,true)
  table(s,[['Regional pilot','Typed KB answers','Banking journeys','Team transfers'],
    ['Eight languages','65/80','32/32','8/8']
  ],.6,3.08,[3.08,3.13,3.05,2.86],.69,[1,2,3])
  point(s,.6,4.9,5.93,'Regional speech limits','Synthetic tests showed weak Gujarati and Punjabi recognition. Native speakers have yet to review the machine-drafted wording.',18)
  point(s,6.91,4.9,5.84,'Accessibility on request','Callers can ask for slower speech or simpler answers in all 11 languages. Each setting lasts for the call unless reset.',18)

  s=page('Organiser test cases','Full task success on 170/184 caller turns (92.4 %)','AU Voice Assist evaluation, Organiser test cases, 1eb8f66',
    'The typed replay used Test Cases.docx and a SIMULATED bank. English scored 83/90, Hindi 83/90 and Hinglish 4/4. The same suite scored 61/184 on the frozen answers build and 164/184 after the personal journey changes. Development used these cases.',E+' — Organiser test cases, 19 December 2026',D+'07z-organiser-cases.md',D+'11a-journeys.md')
  table(s,[['Task group','Full success'],['Savings','18/20'],['Fixed deposits','14/20'],['Loans and instalments','20/20'],['Credit cards','22/24'],['Debit controls','20/20'],['Transactions','22/24'],['Relationship summary','14/14'],['Recommendations','16/16'],['Appendix','24/28']],.6,1.43,[3.85,1.99],.52,[1],17)
  point(s,6.92,1.5,5.83,'Typed requests','English 83/90, Hindi 83/90 and Hinglish 4/4. The test excluded speech recognition and playback.',18)
  point(s,6.92,3.17,5.83,'Verification and confirmation','The replay recorded 0 disclosures before verification and 0 unconfirmed writes.',18)
  point(s,6.92,4.76,5.83,'Remaining misses','Some savings and deposit questions led to clarification. Other misses involved an extra masked card ending without explicit cancellation and a transaction mismatch.',17)

  s=page('Private text evaluation','139/160 public answers were fully correct (86.9 %)','AU Voice Assist evaluation, Final text run, 1eb8f66',
    'Each difficult call passed only if every answerable turn was complete and correct. Containment counts calls that stayed automated, even when the assistant missed a condition. The assistant gave the right fees but wrongly said it could not calculate them together.',E+' — Final text run, 19 December 2026')
  table(s,[['Language','Fully correct'],['English','46/51'],['Hindi','47/56'],['Hinglish','46/53']],.6,1.52,[2.76,2.51],.72,[1])
  table(s,[['Measure','Result'],['Difficult calls','12/21 (57.1 %)'],['Understanding','91.2 %'],['Containment','96.2 %']],6.32,1.52,[3.4,3],.72,[1])
  point(s,.6,4.76,5.88,'Factual checks','There were 0 wrong figures. The grader flagged 1 of 193 turns for a false claim about combining fees.',17)
  point(s,6.32,4.76,6.38,'Text latency and grading','Text latency was 2.22 s at p50 and 5.32 s at p95. Ember graded the replies, with hand checks. All 11 calls that timed out ran once more.',17)

  s=page('Operating cost','Estimated cost per connected minute','AU Voice Assist evaluation, Cost per connected minute',
    'The estimate combines text processing with an assumed mix of caller and assistant speech. A longer spoken answer or use of fallback services changes the bill. We have yet to measure the full cost of live calls.',E+' — Cost per connected minute',D+'02d-gnani-speech.md — cost assumptions')
  label(s,'₹2.33',.6,1.71,5.5,1.28,76,purple,true)
  label(s,'per connected minute',.64,3.12,5.4,.55,25,violet,true)
  label(s,'This projection depends on how long the caller speaks and how much the assistant reads aloud.',.65,3.99,5.33,1.67,20)
  table(s,[['Estimated cost','Per minute'],['Text processing','₹1.68'],['Gnani speech','₹0.65'],['Total','₹2.33']],6.37,1.64,[4.05,2.24],.92,[1])
  label(s,'The estimate excludes hosting, carrier fees, taxes and retries. Actual costs also depend on fallback use.',.65,6.04,12,.72,17,grey)

  s=page('Sample audit trail','One call from balance request to Cards handoff','D6 redacted audit trail, events 1–29, build 094243f',
    'This earlier typed call used fake speech and a live product writer. Control denied the first request before the bank received it. The log then shows a verified balance read, a public deposit answer and a Cards receipt. That receipt only proves delivery.',D+'d6-audit-trail.md — One SIMULATED call, local typed replay at 094243f')
  table(s,[['Events','Decision','What the redacted record shows'],
    ['1–7','Verification','Control denied the balance request before any bank call. The keypad verifier then returned VERIFIED.'],
    ['8–19','Account selection','The first read returned CHOOSE_ACCOUNT. After selection, the second returned OK before the balance reply.'],
    ['20–22','Public answer','The assistant answered a fixed deposit question without a bank call. The log identifies the knowledge base version.'],
    ['23–29','Cards handoff','The queue acknowledged delivery R1 with receipt R2. The call ended without evidence of a resolution.']
  ],.6,1.47,[1.33,3.04,7.75],.85,[],17.5)
  label(s,'The export omits the customer ID, account, amount, keypad digits, verification proof and transcript.',.61,6.12,12.1,.54,17,violet,true)

  s=page('Agent console','What the receiving team can see','Local Playwright captures, SIMULATED queue replay',
    'These screens come from a separate set of synthetic transfers. The receiving agent can see the language and verification status alongside the decision history. The dashboard groups unresolved requests by reason and language. These are demo records, so the counts tell us nothing about live demand.',A+' — Teams and audit','Local Playwright captures at 62cdd2b, scripts.queue_demo and app.console')
  label(s,'SIMULATED transfer',.6,1.38,6.2,.44,21,violet,true)
  label(s,'SIMULATED analytics',9.02,1.38,4.1,.44,21,violet,true)
  pic(s,'queue',.48,1.93,8.25,4.73)
  pic(s,'analytics',8.93,1.94,3.95,4.6)

  s=page('Phase 3 review','What changed between the proposal and the demo','Phase 3 idea submission and AU Voice Assist architecture',
    'The original design promised a deposit answer, a verified balance, a temporary block and a handoff. The demo keeps those journeys, and the free rehearsal shows a permanent block. The voice stack changed to secure WebSockets and Gnani. The queue can acknowledge a transfer, but there is no live contact centre.', 'UC3_idea_submission.md — What happens on a call, Technology and fallbacks, Ten build days',R+' — Demo journeys and Disclosures',A+' — Call flow and Teams and audit',D+'03-control-layer.md',D+'06a-production-local.md',E+' — Cost per connected minute')
  table(s,[['Phase 3 promise','What the prototype delivers'],
    ['Product answers and private balances','Public answers cite the organiser’s documents. Personal reads require keypad verification and masked account selection.'],
    ['Temporary debit block','Control supports temporary blocks. The free browser rehearsal also demonstrates a permanent block with separate confirmation.'],
    ['WebRTC and speech fallbacks','The browser streams over secure WebSockets. Gnani handles speech with OpenAI backup. Luna and Ember handle product answers.'],
    ['Transfer with context','The SIMULATED queue returns a receipt. The console shows a redacted history and analytics. A live agent cannot join the audio.'],
    ['Measured operating cost','Cost per connected minute remains a projection. The team has yet to measure full costs on live calls.']
  ],.6,1.44,[4.04,8.08],.86,[],17)

  s=pres.addSlide({masterName:'DARK'})
  label(s,'LIMITATIONS AND ROADMAP',.71,.21,12,.38,15,orange,true,{charSpacing:2})
  label(s,'What remains before live banking calls',.68,.58,12,.83,39,white,true,{objectName:'Title'})
  ;[['Answer quality','Retest mixed-language questions, changes of subject and implied amounts. Earlier builds sometimes missed conditions or totals.'],
    ['Speech and privacy','Test regional speech with native speakers on noisy lines. Update the provider notice to cover audio that speech services receive before filtering.'],
    ['Live operations','Measure the time from the caller’s last word to audible speech and the full cost per minute. Validate bank and contact-centre connections.']
  ].forEach(([title,body],i)=>{
    label(s,title,.72,1.53+1.12*i,3.48,.96,22,lav,true)
    label(s,body,4.25,1.53+1.12*i,8.24,.96,19,white)
  })
  label(s,'Repository',.72,5.1,5.95,.41,17,lav,true)
  label(s,'live demo, started on request',7.02,5.1,5.9,.41,17,lav,true)
  link(s,repo,.72,5.57,6.25,17)
  link(s,demo,7.02,5.57,5.9,17)
  label(s,'Thank you',.71,6.23,5,.58,30,orange,true)
  label(s,'AU Voice Assist, Known limitations and Evaluation',.73,7,11,.28,11,lav)
  notes(s,'The next step is to test harder conversations and hear how the system performs on real phone lines. We also need to explain where audio goes and measure the full cost of a call. You can explore the code here or ask me to start the live demo. Thank you.',[R+' — Disclosures and Known limitations',E+' — Known failure modes, Speech and interruptions, Industry context, Cost per connected minute',A+' — Verification and authority'])

  // Embed the Phase 3 palette without the original external PPTX_SKILL dependency.
  const zip=await JSZip.loadAsync(await pres.write({outputType:'nodebuffer'}))
  // Give the spoken script and references distinct native notes paragraphs.
  for (const file of zip.file(/^ppt\/notesSlides\/notesSlide\d+\.xml$/)) {
    const xml=await file.async('string')
    const body=xml.match(/<a:p><a:r><a:rPr [^>]+\/><a:t>(Notes[\s\S]*?)<\/a:t>[\s\S]*?<\/a:p>/)
    if(!body) throw Error('Missing notes in '+file.name)
    const paragraphs=body[1].split(/\r?\n/).map(line=>{
      if(!line) return '<a:p/>'
      const heading=['Notes','Sources'].includes(line)
      const style=heading?'<a:pPr><a:buNone/></a:pPr>':'<a:pPr marL="285750" indent="-228600"><a:buChar char="•"/></a:pPr>'
      return `<a:p>${style}<a:r><a:rPr lang="en-US" b="${heading?1:0}"/><a:t>${line}</a:t></a:r></a:p>`
    })
    zip.file(file.name,xml.replace(body[0],paragraphs.join('')))
  }
  // PptxGenJS declares a master per slide even though these layouts share one.
  const types='[Content_Types].xml'
  zip.file(types,(await zip.file(types).async('string')).replace(
    /<Override PartName="\/(ppt\/slideMasters\/slideMaster\d+\.xml)"[^>]*\/>/g,
    (entry,part)=>zip.file(part)?entry:''))
  const theme='ppt/theme/theme1.xml'
  const colors=Object.entries(THEME.colors).map(([key,val])=>`<a:${key}><a:srgbClr val="${val}"/></a:${key}>`).join('')
  zip.file(theme,(await zip.file(theme).async('string')).replace(/<a:clrScheme .*?<\/a:clrScheme>/s,
    `<a:clrScheme name="AU Voice Assist">${colors}</a:clrScheme>`))
  fs.writeFileSync(OUT,await zip.generateAsync({type:'nodebuffer',compression:'DEFLATE'}))
})()
