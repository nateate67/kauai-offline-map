import urllib.parse,pyarrow.parquet as pq,pyarrow.compute as pc,pyarrow as pa,urllib.request,re,sys,os,io,fsspec,json,time
from concurrent.futures import ThreadPoolExecutor
B='https://overturemaps-us-west-2.s3.amazonaws.com/'; R='release/2026-12-16.0/'
BB=(-159.82,21.84,-159.26,22.26)
fs=fsspec.filesystem('https',client_kwargs={'trust_env':True})
def ls(p):
    out=[];tok=''
    while 1:
        x=urllib.request.urlopen(B+'?list-type=2&prefix='+p+tok).read().decode()
        out+=re.findall('<Key>(.*?)</Key>',x)
        m=re.search('<NextContinuationToken>(.*?)<',x)
        if not m: return [o for o in out if o.endswith('.parquet')]
def one(k):
    for t in range(4):
        try:
            f=pq.ParquetFile(fs.open(B+k,block_size=2**20,cache_type='readahead'))
            md=f.metadata;idx={md.schema.column(i).path:i for i in range(md.num_columns)}
            g=[]
            for i in range(md.num_row_groups):
                r=md.row_group(i);s=lambda n:r.column(idx['bbox.'+n]).statistics
                if s('xmin').min<=BB[2] and s('xmax').max>=BB[0] and s('ymin').min<=BB[3] and s('ymax').max>=BB[1]: g.append(i)
            if not g: return None
            t=f.read_row_groups(g);b=t['bbox'].combine_chunks()
            m=pc.and_(pc.and_(pc.less_equal(b.field('xmin'),BB[2]),pc.greater_equal(b.field('xmax'),BB[0])),pc.and_(pc.less_equal(b.field('ymin'),BB[3]),pc.greater_equal(b.field('ymax'),BB[1])))
            return t.filter(m)
        except Exception as e: err=e;time.sleep(1)
    print('FAIL',k,repr(err),flush=True)
for th,ty in [a.split('/') for a in sys.argv[1:]]:
    ks=ls(f'{R}theme={th}/type={ty}/')
    with ThreadPoolExecutor(16) as ex: ts=[t for t in ex.map(one,ks) if t is not None and len(t)]
    t=pa.concat_tables(ts,promote_options='permissive') if ts else None
    print(ty,len(ks),'files',len(t) if t else 0,flush=True)
    if t: pq.write_table(t,f'data/{ty}.parquet')
