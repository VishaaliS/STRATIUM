for(const box of document.querySelectorAll('section')){
 const result=document.createElement('output')
 for(const answer of box.dataset.options.split('|')){
 const button=document.createElement('button')
 button.textContent=answer
 button.onclick=()=>result.textContent=answer===box.dataset.key?'Correct. '+box.dataset.why:'Try again. '+box.dataset.hint
 box.append(button)
 }
 box.append(result)
}
