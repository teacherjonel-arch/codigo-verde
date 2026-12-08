import unittest, tempfile, os, json, io
from pathlib import Path
TEMP=tempfile.TemporaryDirectory()
os.environ['DB_PATH']=str(Path(TEMP.name)/'test.sqlite3')
os.environ['TEACHER_PASSWORD']='test-password-long-not-real'
import server

def call(path, data=None, cookie='', csrf=True):
    body=json.dumps(data).encode() if data is not None else b''
    env={'PATH_INFO':'/api/'+path,'REQUEST_METHOD':'POST' if data is not None else 'GET','CONTENT_LENGTH':str(len(body)),'wsgi.input':io.BytesIO(body),'HTTP_COOKIE':cookie,'REMOTE_ADDR':'127.0.0.1'}
    if csrf: env['HTTP_X_CV_REQUEST']='1'
    out={}
    def start(status,headers): out.update(status=int(status.split()[0]),headers=dict(headers))
    result=json.loads(b''.join(server.application(env,start))); return out['status'],result,out['headers'].get('Set-Cookie','').split(';')[0]
class Flows(unittest.TestCase):
    def test_full_class(self):
        self.assertEqual(call('classes')[0],403)
        self.assertEqual(call('login',{'role':'teacher','password':'wrong'})[0],401)
        self.assertEqual(call('login',{'role':'teacher','password':os.environ['TEACHER_PASSWORD']},csrf=False)[0],403)
        status,_,teacher=call('login',{'role':'teacher','password':os.environ['TEACHER_PASSWORD']}); self.assertEqual(status,200)
        status,cls,_=call('classes',{'name':'Agronomía','count':35},teacher); self.assertEqual(status,200); self.assertEqual(len(cls['codes']),35)
        cookies=[]
        for row in cls['codes']:
            status,_,c=call('login',{'role':'student','code':row['code']}); self.assertEqual(status,200); cookies.append(c)
        s=cookies[0]; other=cookies[1]
        self.assertEqual(call('classes',cookie=s)[0],403)
        self.assertEqual(call('results',{'class_id':cls['id']},s)[0],403)
        self.assertEqual(call('answer',{'mission':1,'question':0,'choice':1},s)[0],403)
        self.assertEqual(call('report',{'body':['a'*25]*3},s)[0],403)
        wrong=call('answer',{'mission':0,'question':0,'choice':1},s)[1]; self.assertFalse(wrong['correct']); self.assertEqual(wrong['progress']['score'],0)
        for m,mission in enumerate(server.CONTENT['missions']):
            for q,item in enumerate(mission['questions']):
                args={'mission':m,'question':q,'choice':item['answer']}; status,r,_=call('answer',args,s); self.assertEqual(status,200); self.assertTrue(r['correct']); score=r['progress']['score']; self.assertEqual(call('answer',args,s)[1]['progress']['score'],score)
        self.assertEqual(call('session',cookie=s)[1]['progress']['score'],70)
        self.assertEqual(call('session',cookie=other)[1]['progress']['score'],0)
        body=['Texto de prueba científico para verificar el flujo.']*3
        self.assertEqual(call('report',{'body':body},s)[0],200)
        self.assertEqual(call('report',{'body':body},s)[0],409)
        rows=call('results',{'class_id':cls['id']},teacher)[1]['students']; student=rows[0]; self.assertIsNone(student['report']['grade'])
        self.assertEqual(call('grade',{'student_id':student['id'],'grade':[10,9,8]},s)[0],403)
        self.assertEqual(call('grade',{'student_id':student['id'],'grade':[10,11,8]},teacher)[0],400)
        self.assertEqual(call('grade',{'student_id':student['id'],'grade':[10,9,8],'feedback':'Bien'},teacher)[0],200)
        self.assertEqual(call('session',cookie=s)[1]['progress']['report']['grade'],[10,9,8])
        self.assertEqual(call('logout',{},s)[0],200); self.assertIsNone(call('session',cookie=s)[1]['role'])
        _,res,_=call('login',{'role':'student','code':cls['codes'][0]['code']}); self.assertEqual(res['progress']['score'],70)
if __name__=='__main__': unittest.main()
