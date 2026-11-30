begin;
select plan(8);
select ok((select relrowsecurity from pg_class where oid='public.conversations'::regclass),'conversations has RLS');
select ok((select relrowsecurity from pg_class where oid='public.demand_signals'::regclass),'demand_signals has RLS');
select ok((select relrowsecurity from pg_class where oid='public.response_drafts'::regclass),'response_drafts has RLS');
select ok((select relrowsecurity from pg_class where oid='public.monitors'::regclass),'monitors has RLS');
insert into auth.users(id,instance_id,aud,role,email,encrypted_password,email_confirmed_at,raw_app_meta_data,raw_user_meta_data,created_at,updated_at)
values
('11111111-1111-4111-8111-111111111111','00000000-0000-0000-0000-000000000000','authenticated','authenticated','owner@example.com','',now(),'{}','{}',now(),now()),
('22222222-2222-4222-8222-222222222222','00000000-0000-0000-0000-000000000000','authenticated','authenticated','outsider@example.com','',now(),'{}','{}',now(),now());
set local role authenticated;
set local "request.jwt.claim.sub"='11111111-1111-4111-8111-111111111111';
insert into public.workspaces(id,name,created_by) values('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','Workspace A',auth.uid());
select ok(public.is_workspace_member('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),'workspace creator becomes a member');
select ok(public.can_manage_workspace('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),'workspace creator becomes an owner');
insert into public.businesses(workspace_id,name,product_description,ideal_customer) values('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','A','A valid product description','Finance teams');
select is((select count(*)::integer from public.businesses),1,'owner can read the workspace business');
set local "request.jwt.claim.sub"='22222222-2222-4222-8222-222222222222';
select is((select count(*)::integer from public.businesses),0,'another user cannot read the workspace business');
select * from finish();
rollback;
