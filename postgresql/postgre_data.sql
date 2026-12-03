ALTER TABLE employees
ADD COLUMN location VARCHAR;

ALTER TABLE employees
ALTER COLUMN salary DROP NOT NULL;

ALTER TABLE employees
ADD COLUMN emp_email VARCHAR(254);

CREATE UNIQUE INDEX ix_employees_emp_email
ON employees (emp_email);

SELECT * FROM employees;


SELECT phone_number, COUNT(*)
FROM employees
WHERE phone_number IS NOT NULL
GROUP BY phone_number
HAVING COUNT(*) > 1;

SELECT employee_id, name, emp_email, phone_number
FROM employees
WHERE phone_number = '+919134567890';


select * from users;



-- to setup the admin role: 
UPDATE users
SET role = 'admin'
WHERE email = 'mohan@mohan.com'
RETURNING email, role;

EXPLAIN (ANALYZE, BUFFERS)
SELECT employee_id, name, department, location, work_type
FROM employees
WHERE department ILIKE 'IT'
ORDER BY name ASC
LIMIT 10 OFFSET 0;

select * from users;

select * from employees;

select * from uploaded_files;

select * from alembic_version;