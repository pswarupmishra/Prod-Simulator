export type Parameters = Record<string, number>
type Parameter = {key:string;label:string}
export const distributions: {id:string;name:string;discrete?:boolean;parameters:Parameter[]}[] = [
  {id:'uniform',name:'Uniform',parameters:[]},
  {id:'normal',name:'Normal',parameters:[{key:'location',label:'Mean'},{key:'scale',label:'Standard deviation'}]},
  {id:'triangular',name:'Triangular',parameters:[{key:'mode',label:'Mode'}]},
  {id:'exponential',name:'Exponential',parameters:[{key:'scale',label:'Scale (mean)'}]},
  {id:'chi-square',name:'Chi-square',parameters:[{key:'df',label:'Degrees of freedom'}]},
  {id:'gamma',name:'Gamma',parameters:[{key:'shape',label:'Shape'},{key:'scale',label:'Scale'}]},
  {id:'beta',name:'Beta',parameters:[{key:'alpha',label:'Alpha'},{key:'beta',label:'Beta'}]},
  {id:'weibull',name:'Weibull',parameters:[{key:'shape',label:'Shape'},{key:'scale',label:'Scale'}]},
  {id:'lognormal',name:'Lognormal',parameters:[{key:'location',label:'Mean of log(X)'},{key:'scale',label:'Std. dev. of log(X)'}]},
  {id:'student-t',name:'Student’s t',parameters:[{key:'df',label:'Degrees of freedom'},{key:'location',label:'Location'},{key:'scale',label:'Scale'}]},
  {id:'f',name:'F distribution',parameters:[{key:'df',label:'Numerator degrees of freedom'},{key:'df2',label:'Denominator degrees of freedom'}]},
  {id:'logistic',name:'Logistic',parameters:[{key:'location',label:'Location'},{key:'scale',label:'Scale'}]},
  {id:'laplace',name:'Laplace',parameters:[{key:'location',label:'Location'},{key:'scale',label:'Scale'}]},
  {id:'cauchy',name:'Cauchy',parameters:[{key:'location',label:'Location'},{key:'scale',label:'Scale'}]},
  {id:'rayleigh',name:'Rayleigh',parameters:[{key:'scale',label:'Scale'}]},
  {id:'poisson',name:'Poisson',discrete:true,parameters:[{key:'lambda',label:'Rate (lambda)'}]},
  {id:'binomial',name:'Binomial',discrete:true,parameters:[{key:'trials',label:'Trials'},{key:'probability',label:'Success probability'}]},
  {id:'geometric',name:'Geometric',discrete:true,parameters:[{key:'probability',label:'Success probability'}]},
  {id:'bernoulli',name:'Bernoulli',discrete:true,parameters:[{key:'probability',label:'Success probability'}]},
  {id:'discrete-uniform',name:'Discrete uniform',discrete:true,parameters:[]},
]

export function defaultParameters(id:string,min:number,max:number):Parameters {
  const range=max-min,mid=min+range/2
  return {location:id==='lognormal'?Math.log(Math.max(Math.abs(mid),.001)):mid,scale:id==='lognormal'?.5:range/(id==='normal'?6:4),mode:mid,df:4,df2:8,shape:2,alpha:2,beta:2,lambda:Math.max(1,mid),trials:Math.max(1,Math.min(20000,Math.round(Math.max(max,1)))),probability:.5}
}

function logGamma(z:number):number {
  const c=[676.5203681218851,-1259.1392167224028,771.3234287776531,-176.6150291621406,12.507343278686905,-.13857109526572012,9.984369578019572e-6,1.5056327351493116e-7]
  if(z<.5)return Math.log(Math.PI)-Math.log(Math.sin(Math.PI*z))-logGamma(1-z)
  z--;let x=.9999999999998099;for(let i=0;i<c.length;i++)x+=c[i]/(z+i+1)
  const t=z+7.5;return .5*Math.log(2*Math.PI)+(z+.5)*Math.log(t)-t+Math.log(x)
}

export function logDensity(id:string,x:number,p:Parameters,min:number,max:number):number {
  const z=(x-p.location)/p.scale
  switch(id){
    case 'uniform':case 'discrete-uniform':return 0
    case 'normal':return -.5*z*z
    case 'triangular':{const height=x<=p.mode?(x-min)/(p.mode-min||1):(max-x)/(max-p.mode||1);return height>0?Math.log(height):-Infinity}
    case 'exponential':return x>=0?-x/p.scale:-Infinity
    case 'chi-square':return x>0?(p.df/2-1)*Math.log(x)-x/2:-Infinity
    case 'gamma':return x>0?(p.shape-1)*Math.log(x)-x/p.scale:-Infinity
    case 'beta':{const v=(x-min)/(max-min);return v>0&&v<1?(p.alpha-1)*Math.log(v)+(p.beta-1)*Math.log1p(-v):-Infinity}
    case 'weibull':return x>0?(p.shape-1)*Math.log(x/p.scale)-Math.pow(x/p.scale,p.shape):-Infinity
    case 'lognormal':return x>0?-Math.log(x)-.5*Math.pow((Math.log(x)-p.location)/p.scale,2):-Infinity
    case 'student-t':return -(p.df+1)/2*Math.log1p(z*z/p.df)
    case 'f':return x>0?(p.df/2-1)*Math.log(x)-(p.df+p.df2)/2*Math.log1p(p.df*x/p.df2):-Infinity
    case 'logistic':return -Math.abs(z)-2*Math.log1p(Math.exp(-Math.abs(z)))
    case 'laplace':return -Math.abs(z)
    case 'cauchy':return -Math.log1p(z*z)
    case 'rayleigh':return x>0?Math.log(x)-x*x/(2*p.scale*p.scale):-Infinity
    case 'poisson':return x>=0?x*Math.log(p.lambda)-p.lambda-logGamma(x+1):-Infinity
    case 'binomial':return x>=0&&x<=p.trials?logGamma(p.trials+1)-logGamma(x+1)-logGamma(p.trials-x+1)+x*Math.log(p.probability)+(p.trials-x)*Math.log1p(-p.probability):-Infinity
    case 'geometric':return x>=1?Math.log(p.probability)+(x-1)*Math.log1p(-p.probability):-Infinity
    case 'bernoulli':return x===0?Math.log1p(-p.probability):x===1?Math.log(p.probability):-Infinity
    default:throw new Error('Choose a distribution.')
  }
}

export function boundedSampler(id:string,min:number,max:number,p:Parameters,random= Math.random):()=>number {
  if(!Number.isFinite(min)||!Number.isFinite(max)||min>max||!Number.isFinite(max-min))throw new Error('Enter valid minimum and maximum bounds.')
  const spec=distributions.find(item=>item.id===id)!
  for(const field of spec.parameters){const v=p[field.key];if(!Number.isFinite(v))throw new Error(`Enter a valid ${field.label.toLowerCase()}.`);if(!['location','mode'].includes(field.key)&&v<=0)throw new Error(`${field.label} must be positive.`)}
  if(spec.parameters.some(f=>f.key==='probability')&&p.probability>=1)throw new Error('Success probability must be between 0 and 1, excluding the endpoints.')
  if(id==='binomial'&&(!Number.isInteger(p.trials)||p.trials>20000))throw new Error('Trials must be a whole number from 1 to 20,000.')
  if(id==='triangular'&&(p.mode<min||p.mode>max))throw new Error('Mode must lie within the selected range.')
  if(min===max){if(spec.discrete&&!Number.isInteger(min))throw new Error('Discrete distributions require integer values.');if(!Number.isFinite(logDensity(id,min,p,min-1,max+1)))throw new Error('The range is outside this distribution’s support.');return()=>min}
  let points:number[]=[]
  if(spec.discrete){let start=Math.ceil(min),end=Math.floor(max);if(['poisson','binomial','bernoulli'].includes(id))start=Math.max(0,start);if(id==='geometric')start=Math.max(1,start);if(id==='binomial')end=Math.min(end,p.trials);if(id==='bernoulli')end=Math.min(end,1);if(end-start>20000)throw new Error('Use a discrete range with at most 20,001 integer values.');for(let x=start;x<=end;x++)points.push(x)}
  else {
    // Nonuniform knots resolve the boundary and tails, plus the natural scale of concentrated densities.
    const anchors=[p.location,0,p.df,p.df/Math.max(p.df2-2,1),p.shape*p.scale,Math.exp(p.location)]
    points=[min,max];for(let i=1;i<4096;i++){const t=i/4096;points.push(min+(max-min)*t*t*t,max-(max-min)*t*t*t)}
    for(const anchor of anchors)for(let i=-256;i<=256;i++){const x=anchor+i*Math.max(p.scale,1e-6)/32;if(x>min&&x<max)points.push(x)}
    points=[...new Set(points)].sort((a,b)=>a-b)
  }
  if(!points.length)throw new Error('The selected range contains no values in this distribution’s support.')
  const logs=points.map(x=>logDensity(id,x,p,min,max)),peak=Math.max(...logs)
  if(!Number.isFinite(peak))throw new Error('The range does not overlap the distribution. Adjust bounds or parameters.')
  const weights=logs.map(v=>Math.exp(v-peak)),cdf:number[]=[];let total=0
  for(let i=0;i<points.length;i++){total+=spec.discrete?weights[i]:i?(weights[i]+weights[i-1])*(points[i]-points[i-1])/2:0;cdf.push(total)}
  if(!(total>0)&&min!==max)throw new Error('Cannot sample this range. Adjust the parameters.')
  return()=>{const target=random()*total;let lo=0,hi=cdf.length-1;while(lo<hi){const mid=(lo+hi)>>>1;if(cdf[mid]<target)lo=mid+1;else hi=mid}if(spec.discrete)return points[lo];const prev=Math.max(0,lo-1),fraction=(target-cdf[prev])/(cdf[lo]-cdf[prev]||1);return Math.min(max,Math.max(min,points[prev]+fraction*(points[lo]-points[prev])))}
}
