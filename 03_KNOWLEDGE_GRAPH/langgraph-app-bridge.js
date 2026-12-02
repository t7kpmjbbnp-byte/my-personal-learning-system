/* SÁCH TRỜI ↔ laptop-local LangGraph bridge. No learner-data writes. */
(function(){
 "use strict";
 const BASE="http://127.0.0.1:8766";
 const style=document.createElement("style");
 style.textContent="#langGraphModal{position:fixed;inset:0;z-index:10020;background:#020817ed;backdrop-filter:blur(12px);padding:16px;overflow:auto;color:#eaf4ff;font:14px/1.55 system-ui}#langGraphModal[hidden]{display:none}#langGraphCard{width:min(720px,100%);margin:4vh auto;padding:20px;border:1px solid #456b91;border-radius:18px;background:linear-gradient(145deg,#12243d,#091629);box-shadow:0 20px 70px #000b}#langGraphModal h2{margin:4px 0 12px;font-size:21px}#langGraphModal label{display:block;margin:12px 0 5px;color:#a9c8e5;font-size:12px}#langGraphModal input,#langGraphModal select,#langGraphModal textarea{width:100%;box-sizing:border-box;padding:11px;border:1px solid #45617e;border-radius:9px;background:#071528;color:#eff7ff;font:inherit}#langGraphModal textarea{min-height:76px;resize:vertical}#langGraphModal .lg-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}#langGraphModal button{border:1px solid #5b83a8;border-radius:9px;padding:9px 12px;background:#173756;color:#f2f8ff;font:700 12px system-ui;cursor:pointer}#langGraphModal button:disabled{opacity:.45;cursor:not-allowed}#langGraphModal .lg-status{padding:10px;border:1px solid #345574;border-radius:9px;background:#0a1b30;color:#c8e5ff;white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}#langGraphModal .lg-warning{border-color:#a77b40;background:#302516;color:#ffdda6}#langGraphModal pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:12px;border-radius:9px;background:#061120;font-size:11px}#langGraphModal .lg-muted{color:#9cb4ce;font-size:11px}";
 document.head.append(style);
 const modal=document.createElement("div");modal.id="langGraphModal";modal.hidden=true;modal.innerHTML='<div id="langGraphCard" role="dialog" aria-modal="true" aria-labelledby="langGraphTitle"><div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><div><div style="font-size:10px;letter-spacing:.16em;color:#8bcfff">LANGGRAPH · LAPTOP BRIDGE</div><h2 id="langGraphTitle">Điều phối buổi học</h2></div><button type="button" id="lgClose">Đóng ✕</button></div><div class="lg-status lg-warning" id="lgStatus" role="status" aria-live="polite">Đang kiểm tra dịch vụ LangGraph trên laptop…</div><div id="lgContent" hidden><p class="lg-muted" id="lgTopic"></p><div class="lg-status" id="lgProgress"></div><label for="lgSource">Nguồn học liệu đã được người học duyệt và ký xác nhận</label><select id="lgSource"><option value="">Chọn nguồn đã duyệt…</option></select><label for="lgObjective">Mục tiêu buổi học</label><textarea id="lgObjective">Ôn tập chủ đề bằng một câu hỏi trắc nghiệm lâm sàng, có gợi ý trước khi giải thích.</textarea><div class="lg-actions"><button type="button" id="lgStart" disabled>Tạo kế hoạch học</button></div><div id="lgPlan" hidden></div></div><p class="lg-muted">Chỉ chạy khi Python bridge đang hoạt động trên laptop. iPhone không tự truy cập localhost của laptop. Tiến trình chỉ được đọc; phê duyệt chỉ tạo đề xuất NOT_WRITTEN, không tăng ánh sáng hay ghi Event Log.</p></div>';
 document.body.append(modal);
 const $=id=>document.getElementById(id);
 let currentThread=null,topicId=null;
 function setStatus(message,warning){$("lgStatus").textContent=message;$("lgStatus").classList.toggle("lg-warning",!!warning)}
 function token(){return typeof syncAccessToken==="string"&&syncAccessToken?syncAccessToken:(localStorage.getItem("sach_troi_session")||sessionStorage.getItem("sach_troi_session")||"")}
 async function request(path,options){const response=await fetch(BASE+path,{...options,cache:"no-store"});const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.error||("HTTP "+response.status));return data}
 async function open(){
  modal.hidden=false;currentThread=null;$("lgPlan").hidden=true;$("lgContent").hidden=true;
  topicId=typeof activeTopic==="string"?activeTopic:"";
  $("lgTopic").textContent=topicId?"Chủ đề đang mở: "+topicId:"Chưa chọn hành tinh/chủ đề.";
  if(!topicId){setStatus("Hãy mở một chủ đề trong bản đồ trước khi gọi LangGraph.",true);return}
  const bearer=token();if(!bearer){setStatus("Bạn cần đăng nhập Cloud trong SÁCH TRỜI trước. LangGraph không tự yêu cầu hoặc lưu mật khẩu.",true);return}
  try{
   const health=await request("/api/health");
   if(!health.ok||health.runtime!=="LangGraph")throw new Error("Dịch vụ trả về không đúng runtime.");
   const context=await request("/api/learner/context?topic_id="+encodeURIComponent(topicId),{headers:{Authorization:"Bearer "+bearer}});
   const p=context.learner_context||{};
   $("lgProgress").textContent="Tiến trình chuẩn từ Worker (chỉ đọc)\n"+(p.title||topicId)+" · ánh sáng "+p.light_level+"/5 · số lần quên "+p.forget_count+" · revision "+p.revision;
   const sources=await request("/api/sources");
   const select=$("lgSource");select.replaceChildren(new Option("Chọn nguồn đã duyệt…",""));
   for(const source of sources.sources||[])select.add(new Option(source.id+" · "+source.reviewer,source.id));
   $("lgContent").hidden=false;
   if(!sources.sources?.length)setStatus("Đã kết nối LangGraph và đọc được tiến trình thật từ Worker. Chưa có source bundle được ký duyệt trên laptop nên graph sẽ không tạo kế hoạch. Không dùng nguồn OCR tạm trích xuất làm nội dung y khoa đã xác thực.",true);
   else setStatus("Đã kết nối LangGraph · SQLite checkpoint · Worker read-only. Chọn nguồn đã ký duyệt để bắt đầu workflow.",false);
   $("lgStart").disabled=!sources.sources?.length;
  }catch(error){
   setStatus("Không kết nối được LangGraph trên laptop. Hãy chạy app_bridge_server.py trên Windows và mở lại.\n"+String(error.message||error)+"\nĐịa chỉ cục bộ: "+BASE,true);
  }
 }
 async function start(){
  const bearer=token(),source=$("lgSource").value,objective=$("lgObjective").value.trim();
  if(!source||!objective){setStatus("Cần chọn nguồn đã duyệt và nhập mục tiêu.",true);return}
  $("lgStart").disabled=true;
  try{
   const result=await request("/api/learning/request",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+bearer},body:JSON.stringify({topic_id:topicId,objective,source_bundle_id:source})});
   currentThread=result.thread_id;
   const plan=$("lgPlan");plan.hidden=false;plan.replaceChildren();
   const heading=document.createElement("h3");heading.textContent="Kế hoạch chờ người học duyệt";plan.append(heading);
   const summary=document.createElement("p");summary.textContent=result.plan.summary;plan.append(summary);
   const refs=document.createElement("p");refs.className="lg-muted";refs.textContent="Nguồn: "+result.source_refs.join(", ");plan.append(refs);
   const warning=document.createElement("div");warning.className="lg-status lg-warning";warning.textContent="Chưa ghi dữ liệu học tập · persistence = "+result.persistence+" · phê duyệt chỉ tạo đề xuất, không ghi Topic State/Event Log.";plan.append(warning);
   const actions=document.createElement("div");actions.className="lg-actions";
   const approve=document.createElement("button");approve.textContent="Duyệt kế hoạch";approve.addEventListener("click",()=>decide(true));
   const reject=document.createElement("button");reject.textContent="Từ chối";reject.addEventListener("click",()=>decide(false));
   actions.append(approve,reject);plan.append(actions);
   setStatus("LangGraph đã chạy workflow và tạm dừng tại cổng duyệt của người học.",false);
  }catch(error){setStatus(String(error.message||error),true);$("lgStart").disabled=false}
 }
 async function decide(approved){
  if(!currentThread)return;
  if(approved&&!confirm("Duyệt kế hoạch? Thao tác này chỉ tạo đề xuất NOT_WRITTEN, không ghi lịch sử học hoặc tăng cấp ánh sáng."))return;
  try{
   const result=await request("/api/learning/decision",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+token()},body:JSON.stringify({thread_id:currentThread,approved})});
   const status=document.createElement("div");status.className="lg-status";status.textContent="Kết quả: "+result.status+"\nDữ liệu học đã ghi: "+(result.learner_data_written?"CÓ":"KHÔNG")+(result.proposal?"\nĐề xuất: "+JSON.stringify(result.proposal,null,2):"");
   $("lgPlan").append(status);currentThread=null;
   setStatus(approved?"Đã duyệt workflow; đề xuất vẫn chưa ghi vào tiến trình thật.":"Đã từ chối workflow; không có dữ liệu học nào được ghi.",false);
  }catch(error){setStatus("Không thể hoàn tất quyết định: "+String(error.message||error),true)}
 }
 document.addEventListener("click",event=>{if(event.target?.id==="langGraphOpen")open()});
 $("lgClose").addEventListener("click",()=>{modal.hidden=true});
 modal.addEventListener("click",event=>{if(event.target===modal)modal.hidden=true});
 $("lgStart").addEventListener("click",start);
 const toolbar=document.querySelector(".toolbar");
 if(toolbar&&!document.getElementById("langGraphOpen")){
  const button=document.createElement("button");button.id="langGraphOpen";button.type="button";button.className="btn";button.textContent="LangGraph · Laptop";button.title="Mở workflow LangGraph trên laptop (dịch vụ cục bộ)";
  const practice=document.getElementById("questionPracticeOpen");
  if(practice)practice.insertAdjacentElement("afterend",button);else toolbar.append(button);
 }
})();