# Draft: asking Zhihu for OAuth (Sign in with Zhihu) access

**Not sent.** You send it from your own email. Fill in the three `[…]` items first:
- `[DOMAIN]`: the live domain from Card 6.3
- `[YOUR NAME]`
- `[TEAM / REGISTRATION ID]`: the name or number shown on your hackathon registration

- **To:** openplatform@zhihu.com
- **Subject:** 知乎黑客松 S3 参赛项目申请 OAuth 登录权限 / Zhihu Hackathon S3 entry: requesting OAuth login access

---

您好，知乎开放平台团队：

我是知乎黑客松 S3「AI × 出海」赛道的参赛者（[TEAM / REGISTRATION ID]），项目名为 **Bridge出海**：一个帮助中国出口企业寻找海外买家、用对方语言沟通、跨时区预约并进行 AI 通话的助手，所有对外沟通都需要老板确认后才发出。项目已经在使用知乎 API 搜索出海经验，并把相关回答作为来源写入"经验库"。

我们希望为项目开通 **知乎 OAuth 登录**（"使用知乎登录"），申请信息如下：

- 应用名称：Bridge出海
- 网站地址：https://[DOMAIN]
- 回调地址（redirect_uri）：https://[DOMAIN]/api/auth/zhihu/callback
- 需要的权限：仅基本信息（用户 ID、昵称、头像），用于创建或关联账号；不发帖、不读取私信
- 用途：评委和用户可以直接用知乎账号登录体验，无需另外注册

比赛提交截止时间为 12 月 7 日（周一）北京时间 10:00，如能在此之前开通将非常感谢。如果需要任何补充材料，请随时告诉我。

谢谢！
[YOUR NAME]

---

Hello Zhihu Open Platform team,

I'm taking part in Zhihu Hackathon S3, "AI × going global" track ([TEAM / REGISTRATION ID]), with **Bridge出海**. It's an assistant that helps Chinese exporters find overseas buyers, write to them in their own language, book meetings across time zones and run AI calls. Every outgoing message waits for the owner's approval. The project already uses the Zhihu API to find going-global experience and saves the answers it uses as sources in its playbook.

We'd like to request **Zhihu OAuth login** ("Sign in with Zhihu") for the project:

- App name: Bridge出海
- Website: https://[DOMAIN]
- Redirect URI: https://[DOMAIN]/api/auth/zhihu/callback
- Scope: basic profile only (user ID, nickname, avatar), used to create or link an account. No posting, no private messages.
- Purpose: judges and users can sign in with their Zhihu account to try it, with no separate sign-up.

Submissions close Monday Dec 7, 10:00 Beijing time, so we'd be very grateful if access could be granted before then. Happy to send anything else you need.

Thank you,
[YOUR NAME]

---

**If access is granted:** put the app ID and key in `backend/.env` as `ZHIHU_OAUTH_APP_ID` / `ZHIHU_OAUTH_APP_KEY` and tell me. I'll add the button and the server-side code flow.
**If it isn't granted by Sunday noon Eastern:** the button stays out, and the product document (Card 6.7) says Zhihu login is waiting on platform approval.
