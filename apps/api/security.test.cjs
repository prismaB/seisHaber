const { pagination,validRole }=require('./dist/security.js');
test.each([{page:-1},{page:1.5},{pageSize:1000},{page:'oops'}])('rejects invalid pagination %j',query=>{expect(()=>pagination(query)).toThrow();});
test('bounded pagination has correct database offset',()=>{expect(pagination({page:'3',pageSize:'20'})).toEqual({page:3,pageSize:20,skip:40});});
test('roles reject unexpected permission values',()=>{expect(()=>validRole('SUPERADMIN')).toThrow();expect(validRole('EDITOR')).toBe('EDITOR');});
