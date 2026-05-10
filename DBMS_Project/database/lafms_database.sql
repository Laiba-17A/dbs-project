-- lost and found management system


-- sequences
create sequence sq_users  start with 1 increment by 1;
create sequence sq_cats   start with 1 increment by 1;
create sequence sq_locs   start with 1 increment by 1;
create sequence sq_items  start with 1 increment by 1;
create sequence sq_claims start with 1 increment by 1;
create sequence sq_notifs start with 1 increment by 1;
create sequence sq_audit  start with 1 increment by 1;
create sequence sq_tags   start with 1 increment by 1;

-- users table
create table users (
    user_id   number primary key,
    full_name varchar2(100) not null,
    email     varchar2(150) not null unique,
    stud_id   varchar2(20)  not null unique,
    pass_hash varchar2(255) not null,
    role      varchar2(10)  default 'student' not null,
    phone     varchar2(20),
    is_active number(1)     default 1 not null,
    created_at timestamp    default current_timestamp,
    constraint chk_role   check (role in ('student','staff','visitor','admin')),
    constraint chk_active check (is_active in (0,1)),
    constraint chk_email  check (email like '%@%')
);

-- categories table
create table categories (
    cat_id   number primary key,
    cat_name varchar2(50)  not null unique,
    cat_desc varchar2(200)
);

-- locations table
create table locations (
    loc_id   number primary key,
    building varchar2(100) not null,
    area     varchar2(100) not null,
    floor    varchar2(20),
    constraint uq_loc unique (building, area)
);

-- items table (main table)
create table items (
    item_id    number primary key,
    user_id    number        not null,
    cat_id     number        not null,
    loc_id     number        not null,
    item_type  varchar2(5)   not null,
    item_name  varchar2(150) not null,
    descr      clob,
    date_lost  date          not null,
    photo_path varchar2(300),
    status     varchar2(10)  default 'active' not null,
    created_at timestamp     default current_timestamp,
    updated_at timestamp     default current_timestamp,
    constraint fk_item_user  foreign key (user_id) references users(user_id)     on delete cascade,
    constraint fk_item_cat   foreign key (cat_id)  references categories(cat_id),
    constraint fk_item_loc   foreign key (loc_id)  references locations(loc_id),
    constraint chk_type      check (item_type in ('lost','found')),
    constraint chk_status    check (status in ('active','claimed','resolved','expired'))
);

-- claims table
create table claims (
    claim_id    number primary key,
    item_id     number       not null,
    claimer_id  number       not null,
    reason      clob         not null,
    status      varchar2(10) default 'pending' not null,
    reviewed_by number,
    reviewed_at timestamp,
    created_at  timestamp    default current_timestamp,
    constraint fk_clm_item  foreign key (item_id)     references items(item_id) on delete cascade,
    constraint fk_clm_user  foreign key (claimer_id)  references users(user_id) on delete cascade,
    constraint fk_clm_rev   foreign key (reviewed_by) references users(user_id),
    constraint chk_clm_stat check (status in ('pending','accepted','rejected'))
);

-- notifications table
create table notifications (
    notif_id   number primary key,
    user_id    number        not null,
    item_id    number,
    notif_type varchar2(30)  not null,
    message    varchar2(500) not null,
    is_read    number(1)     default 0 not null,
    created_at timestamp     default current_timestamp,
    constraint fk_notif_usr  foreign key (user_id) references users(user_id) on delete cascade,
    constraint fk_notif_itm  foreign key (item_id) references items(item_id) on delete set null,
    constraint chk_ntype     check (notif_type in ('match_found','claim_submitted','claim_accepted','claim_rejected','item_resolved')),
    constraint chk_nread     check (is_read in (0,1))
);

-- audit log table
create table audit_log (
    log_id      number primary key,
    user_id     number,
    action      varchar2(10)  not null,
    tbl_name    varchar2(50)  not null,
    rec_id      number,
    descr       varchar2(500),
    done_at     timestamp     default current_timestamp,
    constraint fk_log_usr  foreign key (user_id) references users(user_id) on delete set null,
    constraint chk_action  check (action in ('INSERT','UPDATE','DELETE','LOGIN','LOGOUT'))
);

-- tags tables
create table tags (
    tag_id   number primary key,
    tag_name varchar2(50) not null unique
);

create table item_tags (
    item_id number not null,
    tag_id  number not null,
    primary key (item_id, tag_id),
    constraint fk_it_item foreign key (item_id) references items(item_id) on delete cascade,
    constraint fk_it_tag  foreign key (tag_id)  references tags(tag_id)  on delete cascade
);

-- triggers for auto increment
create or replace trigger trg_users
before insert on users for each row
begin
    if :new.user_id is null then
        select sq_users.nextval into :new.user_id from dual;
    end if;
end;
/

create or replace trigger trg_cats
before insert on categories for each row
begin
    if :new.cat_id is null then
        select sq_cats.nextval into :new.cat_id from dual;
    end if;
end;
/

create or replace trigger trg_locs
before insert on locations for each row
begin
    if :new.loc_id is null then
        select sq_locs.nextval into :new.loc_id from dual;
    end if;
end;
/

create or replace trigger trg_items
before insert on items for each row
begin
    if :new.item_id is null then
        select sq_items.nextval into :new.item_id from dual;
    end if;
end;
/

create or replace trigger trg_claims
before insert on claims for each row
begin
    if :new.claim_id is null then
        select sq_claims.nextval into :new.claim_id from dual;
    end if;
end;
/

create or replace trigger trg_notifs
before insert on notifications for each row
begin
    if :new.notif_id is null then
        select sq_notifs.nextval into :new.notif_id from dual;
    end if;
end;
/

create or replace trigger trg_audit
before insert on audit_log for each row
begin
    if :new.log_id is null then
        select sq_audit.nextval into :new.log_id from dual;
    end if;
end;
/

create or replace trigger trg_tags
before insert on tags for each row
begin
    if :new.tag_id is null then
        select sq_tags.nextval into :new.tag_id from dual;
    end if;
end;
/

-- log every new item insert
create or replace trigger trg_log_insert
after insert on items for each row
begin
    insert into audit_log (user_id, action, tbl_name, rec_id, descr)
    values (:new.user_id, 'INSERT', 'items', :new.item_id,
            'new ' || :new.item_type || ': ' || :new.item_name);
end;
/

-- log item deletes
create or replace trigger trg_log_delete
before delete on items for each row
begin
    insert into audit_log (user_id, action, tbl_name, rec_id, descr)
    values (:old.user_id, 'DELETE', 'items', :old.item_id,
            'deleted: ' || :old.item_name);
end;
/

-- auto expire items older than 30 days
create or replace trigger trg_expire
before update on items for each row
begin
    if :new.status = 'active' and (sysdate - :old.date_lost) > 30 then
        :new.status := 'expired';
    end if;
end;
/

-- update timestamp on item change
create or replace trigger trg_upd_ts
before update on items for each row
begin
    :new.updated_at := current_timestamp;
end;
/

-- views
create or replace view v_items_full as
select
    i.item_id,
    i.item_type,
    i.item_name,
    i.status,
    i.date_lost,
    i.descr,
    i.created_at,
    u.full_name  as rep_name,
    u.email      as rep_email,
    u.role       as rep_role,
    c.cat_name,
    l.building || ' - ' || l.area ||
        case when l.floor is not null then ', floor ' || l.floor else '' end as loc_full
from items i
join users     u on i.user_id = u.user_id
join categories c on i.cat_id  = c.cat_id
join locations  l on i.loc_id  = l.loc_id;

-- only active items
create or replace view v_active as
select * from v_items_full where status = 'active';

-- pending claims with context
create or replace view v_pend_claims as
select
    cl.claim_id,
    cl.reason,
    cl.created_at  as claim_date,
    i.item_name,
    i.item_type,
    i.status       as item_status,
    uo.full_name   as rep_name,
    uo.email       as rep_email,
    uc.full_name   as claimer_name,
    uc.email       as claimer_email
from claims cl
join items i      on cl.item_id    = i.item_id
join users uo     on i.user_id     = uo.user_id
join users uc     on cl.claimer_id = uc.user_id
where cl.status = 'pending';

-- user activity summary
create or replace view v_user_activity as
select
    u.user_id,
    u.full_name,
    u.email,
    u.role,
    count(distinct i.item_id)                            as total_items,
    sum(case when i.item_type = 'lost'  then 1 else 0 end) as lost_cnt,
    sum(case when i.item_type = 'found' then 1 else 0 end) as found_cnt,
    count(distinct cl.claim_id)                          as claims_made
from users u
left join items  i  on i.user_id    = u.user_id
left join claims cl on cl.claimer_id = u.user_id
group by u.user_id, u.full_name, u.email, u.role;

-- procedures

-- student: search items by keyword
create or replace procedure sp_search (
    p_kw     in varchar2,
    p_type   in varchar2,
    p_cursor out sys_refcursor
) as
begin
    open p_cursor for
        select
            i.item_id,
            i.item_type,
            i.item_name,
            i.status,
            i.date_lost,
            i.descr,
            c.cat_name,
            l.building || ', ' || l.area as location,
            u.full_name as posted_by
        from items i
        join categories c on i.cat_id  = c.cat_id
        join locations  l on i.loc_id  = l.loc_id
        join users      u on i.user_id = u.user_id
        where i.status = 'active'
          and (p_type is null or i.item_type = p_type)
          and (
              lower(i.item_name) like '%' || lower(p_kw) || '%' or
              lower(i.descr)     like '%' || lower(p_kw) || '%' or
              lower(l.building)  like '%' || lower(p_kw) || '%' or
              lower(l.area)      like '%' || lower(p_kw) || '%'
          )
        order by i.date_lost desc;
end;
/

-- student: submit a claim
create or replace procedure sp_claim (
    p_item_id  in number,
    p_user_id  in number,
    p_reason   in varchar2,
    p_result   out varchar2
) as
    v_type   varchar2(5);
    v_status varchar2(10);
    v_dup    number := 0;
begin
    select item_type, status into v_type, v_status
    from items where item_id = p_item_id for update;

    select count(*) into v_dup
    from claims where item_id = p_item_id and claimer_id = p_user_id;

    if v_type != 'found' then
        p_result := 'error: can only claim found items.';
        rollback;
    elsif v_status != 'active' then
        p_result := 'error: item not available.';
        rollback;
    elsif v_dup > 0 then
        p_result := 'error: already claimed by you.';
        rollback;
    else
        insert into claims (item_id, claimer_id, reason)
        values (p_item_id, p_user_id, p_reason);

        update items set status = 'claimed' where item_id = p_item_id;

        insert into audit_log (user_id, action, tbl_name, rec_id, descr)
        values (p_user_id, 'INSERT', 'claims', sq_claims.currval,
                'claim on item ' || p_item_id);

        commit;
        p_result := 'success: claim submitted.';
    end if;
exception
    when others then
        rollback;
        p_result := 'error: ' || sqlerrm;
end;
/

-- student: get own notifications
create or replace procedure sp_notifs (
    p_user_id in number,
    p_cursor  out sys_refcursor
) as
begin
    open p_cursor for
        select
            n.notif_id,
            n.notif_type,
            n.message,
            n.is_read,
            n.created_at,
            i.item_name
        from notifications n
        left join items i on n.item_id = i.item_id
        where n.user_id = p_user_id
        order by n.created_at desc;
end;
/

-- staff: get resolved items this month
create or replace procedure sp_resolved (
    p_cursor out sys_refcursor
) as
begin
    open p_cursor for
        select
            i.item_id,
            i.item_name,
            i.item_type,
            c.cat_name,
            l.building || ', ' || l.area as location,
            u.full_name    as posted_by,
            u.email        as poster_email,
            to_char(i.updated_at, 'dd mon yyyy hh24:mi') as done_at,
            (select cl.claimer_id
             from claims cl
             where cl.item_id = i.item_id
               and cl.status  = 'accepted'
               and rownum     = 1) as claimer_id
        from items i
        join users      u on i.user_id = u.user_id
        join categories c on i.cat_id  = c.cat_id
        join locations  l on i.loc_id  = l.loc_id
        where i.status     = 'resolved'
          and i.updated_at >= trunc(sysdate, 'mm')
        order by i.updated_at desc;
end;
/

-- admin: resolve or reject a claim
create or replace procedure sp_resolve (
    p_claim_id in number,
    p_admin_id in number,
    p_decision in varchar2,
    p_result   out varchar2
) as
    v_item_id  number;
    v_claimer  number;
begin
    select item_id, claimer_id into v_item_id, v_claimer
    from claims where claim_id = p_claim_id for update;

    update claims
    set status      = p_decision,
        reviewed_by = p_admin_id,
        reviewed_at = current_timestamp
    where claim_id = p_claim_id;

    if p_decision = 'accepted' then
        update items set status = 'resolved' where item_id = v_item_id;
        insert into notifications (user_id, item_id, notif_type, message)
        values (v_claimer, v_item_id, 'claim_accepted', 'your claim has been accepted!');
    else
        update items set status = 'active' where item_id = v_item_id;
        insert into notifications (user_id, item_id, notif_type, message)
        values (v_claimer, v_item_id, 'claim_rejected', 'your claim was rejected. item is active again.');
    end if;

    insert into audit_log (user_id, action, tbl_name, rec_id, descr)
    values (p_admin_id, 'UPDATE', 'claims', p_claim_id,
            'claim ' || p_decision || ' by admin ' || p_admin_id);

    commit;
    p_result := 'success: claim ' || p_decision || '.';
exception
    when others then
        rollback;
        p_result := 'error: ' || sqlerrm;
end;
/

-- admin: delete a user
create or replace procedure sp_del_user (
    p_admin_id in number,
    p_user_id  in number,
    p_result   out varchar2
) as
    v_name varchar2(100);
begin
    select full_name into v_name from users where user_id = p_user_id;

    delete from users where user_id = p_user_id;

    insert into audit_log (user_id, action, tbl_name, rec_id, descr)
    values (p_admin_id, 'DELETE', 'users', p_user_id,
            'admin deleted: ' || v_name);

    commit;
    p_result := 'success: ' || v_name || ' deleted.';
exception
    when others then
        rollback;
        p_result := 'error: ' || sqlerrm;
end;
/

-- seed data

insert into categories (cat_id, cat_name, cat_desc) values (sq_cats.nextval, 'Electronics',  'Phones, laptops, earphones, chargers');
insert into categories (cat_id, cat_name, cat_desc) values (sq_cats.nextval, 'Documents',    'Student IDs, CNICs, library cards');
insert into categories (cat_id, cat_name, cat_desc) values (sq_cats.nextval, 'Personal',     'Wallets, bags, water bottles, glasses');
insert into categories (cat_id, cat_name, cat_desc) values (sq_cats.nextval, 'Keys',         'Car keys, home keys, locker keys');
insert into categories (cat_id, cat_name, cat_desc) values (sq_cats.nextval, 'Clothing',     'Jackets, scarves, hats, lab coats');
insert into categories (cat_id, cat_name, cat_desc) values (sq_cats.nextval, 'Other',        'Books, stationery, miscellaneous');

insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'Main Block',     'Cafeteria',        'Ground');
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'CS Department',  'Computer Lab B',   '1st');
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'CS Department',  'Corridor',         '2nd');
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'Library',        'Study Area',       '2nd');
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'Main Block',     'Parking Lot C',    null);
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'Admin Block',    'Main Gate',        'Ground');
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'Sports Complex', 'Changing Rooms',   null);
insert into locations (loc_id, building, area, floor) values (sq_locs.nextval, 'CS Department',  'Lecture Hall 101', '1st');

insert into users (user_id, full_name, email, stud_id, pass_hash, role, phone) values
(sq_users.nextval, 'Arshia Azeem',   'arshia@nu.edu.pk',  '24K-0012', '$2b$10$hash1', 'student', '0301-1234567');
insert into users (user_id, full_name, email, stud_id, pass_hash, role, phone) values
(sq_users.nextval, 'Laiba Javed',    'laiba@nu.edu.pk',   '24K-0014', '$2b$10$hash2', 'student', '0302-7654321');
insert into users (user_id, full_name, email, stud_id, pass_hash, role, phone) values
(sq_users.nextval, 'Dr. Ali Hassan', 'ali@nu.edu.pk',     'STF-0021', '$2b$10$hash3', 'staff',   '0333-1112233');
insert into users (user_id, full_name, email, stud_id, pass_hash, role, phone) values
(sq_users.nextval, 'Admin NUCES',    'admin@nu.edu.pk',   'ADM-0001', '$2b$10$hash4', 'admin',   '0311-9876543');
insert into users (user_id, full_name, email, stud_id, pass_hash, role, phone) values
(sq_users.nextval, 'Sara Khan',      'sara@nu.edu.pk',    '24K-0050', '$2b$10$hash5', 'student', '0300-5556677');

insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 1, 2, 1, 'lost',  'Student ID Card',    'FAST-NUCES ID, navy blue lanyard.',         to_date('2025-04-24','YYYY-MM-DD'), 'active');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 3, 1, 2, 'found', 'iPhone 14 Pro',      'Black iPhone, cracked screen protector.',   to_date('2025-04-25','YYYY-MM-DD'), 'active');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 2, 4, 5, 'lost',  'Toyota Car Keys',    'Red keychain with USB drive.',              to_date('2025-04-23','YYYY-MM-DD'), 'active');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 3, 3, 4, 'found', 'Blue Nike Backpack', 'Has notebooks inside, at admin office.',    to_date('2025-04-25','YYYY-MM-DD'), 'claimed');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 1, 1, 3, 'lost',  'AirPods Pro Case',   'White case, name sticker on back.',         to_date('2025-04-22','YYYY-MM-DD'), 'active');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 3, 2, 6, 'found', 'CNIC / National ID', 'Expired CNIC found near main entrance.',    to_date('2025-04-24','YYYY-MM-DD'), 'resolved');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 5, 3, 7, 'lost',  'Black Wallet',       'Leather wallet with debit card and cash.',  to_date('2025-04-26','YYYY-MM-DD'), 'active');
insert into items (item_id, user_id, cat_id, loc_id, item_type, item_name, descr, date_lost, status) values
(sq_items.nextval, 2, 5, 8, 'found', 'Grey Hoodie',        'FAST hoodie on lecture hall seat.',         to_date('2025-04-26','YYYY-MM-DD'), 'active');

insert into claims (claim_id, item_id, claimer_id, reason, status, reviewed_by, reviewed_at) values
(sq_claims.nextval, 4, 2, 'This is my bag, has my Discrete Math notes and a purple pencil case.', 'pending', null, null);
insert into claims (claim_id, item_id, claimer_id, reason, status, reviewed_by, reviewed_at) values
(sq_claims.nextval, 6, 5, 'That is my CNIC. My name is Sara Khan, ID ends in 7743.', 'accepted', 4, current_timestamp);

insert into notifications (notif_id, user_id, item_id, notif_type, message) values
(sq_notifs.nextval, 1, 2, 'match_found',     'A found iPhone matches your lost item.');
insert into notifications (notif_id, user_id, item_id, notif_type, message) values
(sq_notifs.nextval, 2, 4, 'claim_submitted', 'Your claim for Blue Nike Backpack was submitted.');
insert into notifications (notif_id, user_id, item_id, notif_type, message) values
(sq_notifs.nextval, 3, 4, 'claim_submitted', 'Someone claimed your found item: Blue Nike Backpack.');
insert into notifications (notif_id, user_id, item_id, notif_type, message) values
(sq_notifs.nextval, 5, 6, 'claim_accepted',  'Your claim for CNIC / National ID was accepted!');

insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'black');
insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'blue');
insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'white');
insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'leather');
insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'broken');
insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'FAST');
insert into tags (tag_id, tag_name) values (sq_tags.nextval, 'red');

insert into item_tags values (1,2);
insert into item_tags values (2,1);
insert into item_tags values (2,5);
insert into item_tags values (3,7);
insert into item_tags values (4,2);
insert into item_tags values (5,3);
insert into item_tags values (7,1);
insert into item_tags values (7,4);
insert into item_tags values (8,1);
insert into item_tags values (8,6);

insert into audit_log (log_id, user_id, action, tbl_name, rec_id, descr) values
(sq_audit.nextval, 1, 'LOGIN',  'users',  1, 'arshia azeem logged in');
insert into audit_log (log_id, user_id, action, tbl_name, rec_id, descr) values
(sq_audit.nextval, 4, 'UPDATE', 'claims', 2, 'admin accepted claim 2 for item 6');

commit;

-- queries

-- q1 (student): browse active items - 4 table join
select
    i.item_id,
    i.item_type,
    i.item_name,
    i.status,
    i.date_lost,
    c.cat_name,
    l.building || ', ' || l.area as location,
    u.full_name as reporter
from items i
join categories c on i.cat_id  = c.cat_id
join locations  l on i.loc_id  = l.loc_id
join users      u on i.user_id = u.user_id
where i.status = 'active'
order by i.created_at desc;

-- q2 (student): keyword search using like
select i.item_name, i.item_type, i.status,
       c.cat_name,
       l.building || ', ' || l.area as location
from items i
join categories c on i.cat_id = c.cat_id
join locations  l on i.loc_id = l.loc_id
where i.status = 'active'
  and (lower(i.item_name) like '%phone%'
    or lower(i.descr)     like '%phone%');

-- q3 (student): my reports with claim count - left join + group by
select
    i.item_id,
    i.item_name,
    i.item_type,
    i.status,
    count(cl.claim_id) as total_claims
from items i
left join claims cl on cl.item_id = i.item_id
where i.user_id = 1
group by i.item_id, i.item_name, i.item_type, i.status;

-- q4 (student): category stats - group by + having + aggregates
select
    c.cat_name,
    count(i.item_id)                                          as total,
    sum(case when i.item_type = 'lost'  then 1 else 0 end)   as lost_cnt,
    sum(case when i.item_type = 'found' then 1 else 0 end)   as found_cnt,
    round(avg(sysdate - i.date_lost), 1)                     as avg_days
from categories c
left join items i on i.cat_id = c.cat_id
group by c.cat_name
having count(i.item_id) > 0
order by total desc;

-- q5 (admin): found items with no claims - not exists
select i.item_id, i.item_name, i.item_type, i.status,
       u.full_name as reporter
from items i
join users u on i.user_id = u.user_id
where i.item_type = 'found'
  and i.status    = 'active'
  and not exists (
      select 1 from claims cl where cl.item_id = i.item_id
  );

-- q6 (admin): top reporters - count, min, max, upper
select * from (
    select
        u.full_name,
        u.role,
        count(i.item_id)                             as rep_count,
        upper(u.email)                               as email_up,
        to_char(min(i.created_at), 'dd mon yyyy')    as first_rep,
        to_char(max(i.created_at), 'dd mon yyyy')    as last_rep,
        round(cast(max(i.created_at) as date) - cast(min(i.created_at) as date)) as days_span
    from users u
    join items i on i.user_id = u.user_id
    group by u.user_id, u.full_name, u.role, u.email
    order by rep_count desc)
where rownum <= 10;

-- q7 (admin): monthly trend - to_char + group by
select
    to_char(created_at, 'YYYY-MM')                           as yr_month,
    count(*)                                                 as total,
    sum(case when item_type = 'lost'    then 1 else 0 end)  as lost,
    sum(case when item_type = 'found'   then 1 else 0 end)  as found,
    sum(case when status    = 'resolved' then 1 else 0 end) as resolved
from items
group by to_char(created_at, 'YYYY-MM')
order by to_char(created_at, 'YYYY-MM') desc;

-- q8 (admin): audit log with user names - left join + coalesce
select * from (
    select
        al.log_id,
        coalesce(u.full_name, 'System')                    as done_by,
        al.action,
        al.tbl_name,
        al.rec_id,
        al.descr,
        to_char(al.done_at, 'dd mon yyyy hh24:mi')         as done_at
    from audit_log al
    left join users u on al.user_id = u.user_id
    order by al.done_at desc)
where rownum <= 50;

-- q9 (staff): resolved items this month - trunc date
select i.item_name, i.item_type,
       u.full_name as reporter,
       to_char(i.updated_at, 'dd mon yyyy') as resolved_on
from items i
join users u on i.user_id = u.user_id
where i.status     = 'resolved'
  and i.updated_at >= trunc(sysdate, 'mm');

-- q10 (staff): users with both lost and found reports - subquery
select u.full_name, u.email, u.role
from users u
where u.user_id in (select user_id from items where item_type = 'lost')
  and u.user_id in (select user_id from items where item_type = 'found');

-- q11 (student): unread notifications per user - correlated subquery
select
    u.user_id,
    u.full_name,
    (select count(*)
     from notifications n
     where n.user_id = u.user_id and n.is_read = 0) as unread
from users u
where u.role != 'admin';

-- q12 (student): item age classification - case expression
select
    item_name,
    item_type,
    status,
    date_lost,
    round(sysdate - date_lost) as days_open,
    case
        when (sysdate - date_lost) <= 7  then 'recent (0-7 days)'
        when (sysdate - date_lost) <= 14 then 'moderate (8-14 days)'
        when (sysdate - date_lost) <= 30 then 'old (15-30 days)'
        else 'expired risk (>30 days)'
    end as age_group
from items
where status = 'active'
order by days_open desc;

-- transactions

-- transaction 1: update item description
begin
    update items
    set descr      = 'Updated: Black iPhone 14 Pro, cracked screen, red case.',
        updated_at = current_timestamp
    where item_id = 2 and user_id = 3;

    insert into audit_log (user_id, action, tbl_name, rec_id, descr)
    values (3, 'UPDATE', 'items', 2, 'user updated item 2 description');

    commit;
end;
/

-- transaction 2: delete own report
begin
    delete from items where item_id = 8 and user_id = 2;

    insert into audit_log (user_id, action, tbl_name, rec_id, descr)
    values (2, 'DELETE', 'items', 8, 'user deleted: Grey Hoodie');

    commit;
end;
/

UPDATE users SET pass_hash = '$2b$12$Wh97Zsers6tm765IVK4BJuZWT0DtNwf7fFNQLl4nMCAXZsG5MLov.' WHERE email = 'admin@nu.edu.pk';
UPDATE users SET pass_hash = '$2b$12$Wh97Zsers6tm765IVK4BJuZWT0DtNwf7fFNQLl4nMCAXZsG5MLov.' WHERE email = 'arshia@nu.edu.pk';
UPDATE users SET pass_hash = '$2b$12$Wh97Zsers6tm765IVK4BJuZWT0DtNwf7fFNQLl4nMCAXZsG5MLov.' WHERE email = 'laiba@nu.edu.pk';
UPDATE users SET pass_hash = '$2b$12$Wh97Zsers6tm765IVK4BJuZWT0DtNwf7fFNQLl4nMCAXZsG5MLov.' WHERE email = 'ali@nu.edu.pk';
UPDATE users SET pass_hash = '$2b$12$Wh97Zsers6tm765IVK4BJuZWT0DtNwf7fFNQLl4nMCAXZsG5MLov.' WHERE email = 'sara@nu.edu.pk';
COMMIT;


