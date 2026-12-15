# 06b · Mumbai demo · SIMULATED banking

## Progress

- Started on task/06b-aws-deploy from f6e1bf7. Reviewed SPEC, TRACEABILITY, DEPLOY, 06a, the hosting advice and organiser manual. M-02 and M-04–M-07 apply to identity and deployment, M-09–M-16 to cost and resources, M-17–M-20 to data and M-22–M-25 to exceptions and cleanup.
- TeamDeveloper SSO confirmed team account 232680382413. The manual header refers to the admin account per the owner's infrastructure notes. Initial Team-Budget-100USD actual USD 0.244. Confirmed the pre-tagged EIP, default VPC and no stacks or parameters. Initial absolute DNS lookup returned NXDOMAIN.
- Provisioned five SecureStrings using file:// from temporary memory-backed files. Created GitHub read-only deploy key 173252017. Owner invitation saved outside Git with mode 600. Installed the Session Manager plugin under the laptop user's local bin.
- CloudFormation validate-template and cfn-lint passed. Stack uses a pinned partial checkout, no CloudWatch shipment and a single persistent 50-cent ledger. Initial CI run 49436445550 was blocked before execution by GitHub billing.
- CREATE_COMPLETE at 01:18:49 UTC. Verified IMDSv2 required, hop limit 1, encrypted 20 GB gp3 and SSM online. Applied missing tags to the primary interface and three group rules. Separate permissions for profile tag listing and application were denied. No retry or alternate role. Dry run resolved the exact stack, five parameter names and retained allocation.
