/** Deterministic teaching scenes. Only convolution/pooling arrays are source data;
 * all other numeric constructions are explicitly labelled educational examples.
 */
export const image=[[1,1,1,0,0],[0,1,1,1,0],[0,0,1,1,1],[0,0,1,1,0],[0,1,1,0,0]];
export const kernel=[[1,0,1],[0,1,0],[1,0,1]];
export const poolInput=[[1,1,2,4],[5,6,7,8],[3,2,1,0],[1,2,3,4]];
export const convolution=image.slice(0,3).map((_,r)=>image[0].slice(0,3).map((_,c)=>kernel.reduce((s,row,i)=>s+row.reduce((t,w,j)=>t+w*image[r+i][c+j],0),0)));
export const pooling=[[6,8],[3,4]];
export function drawScene(canvas,{id,step}){
 const ctx=canvas.getContext('2d'),width=390,height=390;ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,canvas.width,canvas.height);ctx.scale(canvas.width/width,canvas.height/height);ctx.fillStyle='#f6f8fb';ctx.fillRect(0,0,width,height);
 const title=(text,y=35)=>{ctx.fillStyle='#172134';ctx.font='22px VazirmatnSlide';ctx.textAlign='center';ctx.direction='rtl';ctx.fillText(text,width/2,y)};
 const matrix=(data,x,y,size=34,active=()=>false)=>data.forEach((row,r)=>row.forEach((v,c)=>{ctx.fillStyle=active(r,c)?'#cfe3ff':'#fff';ctx.fillRect(x+c*size,y+r*size,size-3,size-3);ctx.fillStyle='#172134';ctx.font='18px Arial';ctx.direction='ltr';ctx.textAlign='center';ctx.fillText(String(v),x+c*size+(size-3)/2,y+r*size+22)}));
 const formula=(text,y)=>{ctx.fillStyle='#245bdf';ctx.font='23px Arial';ctx.direction='ltr';ctx.textAlign='center';ctx.fillText(text,width/2,y)};
 const phase=Math.max(0,Math.min(8,step));
 if(id.includes('convolution')){title('عددهای مثال درس · حرکت پنجره');const r=Math.floor(phase/3),c=phase%3;matrix(image,12,68,34,(i,j)=>i>=r&&i<r+3&&j>=c&&j<c+3);matrix(kernel,208,68,34);matrix(convolution.map((row,i)=>row.map((v,j)=>i*3+j<=phase?v:'?')),130,265,39);formula(`(${r+1},${c+1}) → ${convolution[r][c]}`,232)}
 else if(id.includes('pooling')){const k=Math.min(3,Math.floor(phase/2)),r=Math.floor(k/2)*2,c=k%2*2;title('بیشینه گیری · عددهای صفحه ۴۸');matrix(poolInput,20,74,45,(i,j)=>i>=r&&i<r+2&&j>=c&&j<c+2);matrix(pooling.map((row,i)=>row.map((v,j)=>i*2+j<=k?v:'?')),235,120,46);formula(`max → ${pooling[Math.floor(k/2)][k%2]}`,315)}
 else if(id.includes('translation')){title('مثال آموزشی · جابجایی همان شکل');const data=Array.from({length:5},()=>Array(6).fill(0));const col=phase%3;for(const [r,c] of [[1,0],[1,1],[2,1],[3,0],[3,1]])data[r][c+col]=1;matrix(data,65,75,40,(r,c)=>data[r][c]===1);title('مختصات عوض می شود؛ وزن فیلتر مشترک است',330)}
 else if(id.includes('local-features')){title('مثال آموزشی · وزن مشترک در مکانهای متفاوت');matrix(image,65,75,40,(r,c)=>r>=Math.floor(phase/3)&&r<Math.floor(phase/3)+3&&c>=phase%3&&c<phase%3+3);formula('same W → different positions',330)}
 else if(id.includes('channels')){title('مثال آموزشی · عمق فیلتر و کانال خروجی');for(let k=0;k<=Math.min(2,phase);k++){ctx.fillStyle=['#e8a6a6','#a6d7b7','#a6c8ed'][k];ctx.fillRect(40+k*30,95+k*24,135,135)}if(phase>=3)formula('3 × 3 × 3 + 1 = 28',310);if(phase>=4)formula('4 × 28 = 112',355);else title('یک فیلتر خروجی برای سه کانال ورودی',355)}
 else if(id.includes('training')){title('مثال آموزشی · دو مسیر، یک وزن');formula('y₁ = w × 1       y₂ = w × 3',100);if(phase>=2)formula('L = ½(y₁² + y₂²)',155);if(phase>=3)formula('∂L/∂w = w × 1² + w × 3²',210);if(phase>=4)formula('w = 2   →   2 + 18 = 20',275);title('جمع سهم مسیرها، بدون ساخت وزن جدا',345)}
 else if(id.includes('lenet')){title('عددهای مرجع · معماری و داده');if(phase>=2)formula('6 × 5 × 5 + 6 = 156',105);if(phase>=4){formula('MNIST: 60,000 / 10,000',185);title('آموزش / آزمون',230)}if(phase>=5)title('اعتبارسنجی را از آموزش جدا می کنیم',290);title('مدل آزمایشگاه با LeNet تاریخی یکی نیست',345)}
}
