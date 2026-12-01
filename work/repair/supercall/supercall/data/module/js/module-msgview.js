/**
 * @desc 客户端消息显示模块
 * @author buji
 * @time 2013-08-27
 */
var hrefTarget = (function(){
    var useragent = window.navigator.userAgent.toLowerCase();
    function chk(reg){
        return new RegExp(reg,'img').test(useragent)
    }
    function isChrome(){        
        return chk('chrome')
    }
    function getChromeVer(){
        return /chrome\/(\d{1,})/mg.exec(useragent)[1]
    }
    return {
        blank:function(){
            //chrome内核小于49版本需要target = '_blank'
            return isChrome() && parseInt(getChromeVer()) < 49
        },
        isChrome: isChrome
    }
})();
window.cdy = hrefTarget.blank() || !hrefTarget.isChrome() ? 'target = "_blank"' : '';

var IMApp = IMApp || {};
IMApp.MessageView = (function($, _) {
    // message content dom
    var $msgview = $('#msgview');
    
    var $doc = $(document);
    
    var hisClicked = false;

    var clientWidth = document.documentElement.clientWidth; // 可视窗口高度
    var clientHeight = document.documentElement.clientHeight; // 可视窗口高度
        
    $(window).resize(function() {
        clientWidth = document.documentElement.clientWidth; // 可视窗口高度
        clientHeight = document.documentElement.clientHeight; // 可视窗口高度
    
        $msgview.css({
            'width': clientWidth,
            'height': clientHeight
        });
    }).resize();
    
    // 新消息显示
    var sendMessage = function(messages) {
        messages = typeof messages === 'object' ? messages : JSON.parse(messages);
        if(!$.isArray(messages)){
            messages=[messages];
        }
        var buf=[];
        for(var i=0,l=messages.length;i<l;i++){
            var message=messages[i];
            var msgtype = message.msgtype;
            var template = _.template($('#tpl_message' + msgtype).html());
            var $dom = template(message);
            buf.push($dom)
        }
        var needScroll = true;
        
        if (Math.abs(clientHeight + $msgview.scrollTop() - $msgview[0].scrollHeight) > 100) {
            needScroll = false;
        }
        
        $msgview.append(buf.join(''));
        
        if (needScroll) {
            setTimeout(function() {
                $msgview.scrollTop(1000000);
            }, 10);
        }
    };

    // 历史消息显示
    var historyMessage = function(messages) {
        var message, msgtype, template, $dom, len;
        messages = typeof messages === 'object' ? messages : JSON.parse(messages);
        var heightBefore = 0, heightAfter = 0, insertDomsHeight = 0;

        $dom = '';
        len = messages.length;

        for (var i = 0; i < len; i++) {
            message = messages[i];
            msgtype = message.msgtype;
            template = _.template($('#tpl_message' + msgtype).html());
            $dom += template(message);
        }

        if (hisClicked) {
            $dom += '<p style="height:5px;margin:0 20px 20px 20px;border-bottom:2px dotted #ccc;">&nbsp;</p>';
        }

        heightBefore = isNaN(+$msgview[0].scrollHeight)?0:(+$msgview[0].scrollHeight);
        
        $($dom).insertAfter($('#im_history_btn'));

        heightAfter = isNaN(+$msgview[0].scrollHeight)?0:(+$msgview[0].scrollHeight);
        insertDomsHeight = heightAfter - heightBefore;
        if (len < 10) { // 网页里点击每次加载10条
            $('#im_history_btn').hide();
        }
        if (len > 10 && len < 1000) {  // 客户端点击每次加载1000条
            $('#im_history_btn').hide();
        }
        if (len > 0) {
            $('#hisline').show();
        }
        //$msgview.scrollTop(1000000);
        var timers = 0;
        var timer = setInterval(function(){
            // $msgview.scrollTop(1000000);
            // alert('insertDomsHeight: ' + insertDomsHeight);
            if(insertDomsHeight){
                var beforeOffset = +$msgview.scrollTop();
                if(beforeOffset < 1){
                    beforeOffset -= 20;
                }
                $msgview.scrollTop(beforeOffset + insertDomsHeight);
            }
            timers ++;
            if(timers == 1) {clearInterval(timer)};
        },5)
        hisClicked = true;
        
    };
    
    var scrollBottom = function(){
        // $msgview.scrollTop(1000000);
        var timers = 0;
        var timer = setInterval(function(){
            $msgview.scrollTop(1000000);
            timers ++;
            if(timers == 10) {clearInterval(timer)};
        },5)
    };
    
    var hideHistoryButton = function(){
        $('#im_history_btn').hide();
    }
	var showHistoryButton = function(){
		$('#im_history_btn').show();
	}
    
    var initEvent = function() {
        var Class_focus = 'message_focus';

        $('#msgview')
            .on('click', '.J_voicebtn', function() {
                var voiceid = $(this).attr('data-id');
                IMApp.MessageView.playVoice(voiceid);
            })
            .on('click', '.message', function() {
                var $this = $(this);

                if ($(this).hasClass(Class_focus)) return;

                $('.' + Class_focus).removeClass(Class_focus);
                $this.addClass(Class_focus);
            });
    };

    return {
        init: function() {
            initEvent();
        },
        /**
         * 发送消息
         * @param message {string} 消息对象，json格式
         *          |- mtype      {string} 发送人   ['me': 自己 'other': 对方]
         *          |- name       {string} 用户昵称
         *          |- avatar     {string} 用户头像
         *          |- time       {string} 消息发送时间
         *          |- src        {string} 图片src
         *          |- width      {string} 图片宽度
         *          |- height     {string} 图片高度
         *          |- goodsTitle {string} 商品名称
         *          |- goodsPrice {string} 商品价格
         *          |- goodsPicurl{string} 商品图片
         *          |- goodsUrl   {string} 商品链接
         *          |- goodsMsgId {string} 带商品信息id
         *          |- height     {string} 图片高度
         *          |- filepath   {string} 文件路径
         *          |- filename   {string} 文件名
         *          |- filesize   {string} 文件大小
         *          |- fileid     {string} 文件id
         *          |- msgtype    {string} 消息类型 [1: 文本消息 2: 图片消息 3: 商品消息 4: 信息提示 5: 文件提示 6: 语音]
         *          |- voiceid    {string} 语音id
         *          |- voicetime  {string} 语音时长
         *          |- voiceisread{string} 语音是否已读 'true' | 'false'
         *          `- content    {string} 消息文本
         */
        send: function(message) {
            sendMessage(message);
        },
        /**
         * 历史消息
         * @param message {array} 消息数组
         */
        history: function(messages) {
            historyMessage(messages);
        },
        scrollBot:function(){
            scrollBottom();
        },
        hideHistoryBtn:function(){
            hideHistoryButton();
        },
		showHistoryBtn:function(){
			showHistoryButton();
		},
        /**
         * 播放声音
         * @param message {string} 语音消息id
         */
        playVoice: function(voiceid) {
            var $voicebtn = $('.J_voicebtn').filter('[data-id=' + voiceid + ']');
            $voicebtn.addClass('message_voice_play');
            $voicebtn.parent().find('.unread').removeClass('unread');
        },
        /**
         * 停止播放
         * @param message {string} 语音消息id
         */
        stopVoice: function(voiceid) {
            $('.J_voicebtn').filter('[data-id=' + voiceid + ']').removeClass('message_voice_play');
        }
    };
}(jQuery, window._));

window.sendMessage = IMApp.MessageView.send;
window.scrollBottom = IMApp.MessageView.scrollBot;
window.historyMessage = IMApp.MessageView.history;
window.stopVoice = IMApp.MessageView.stopVoice;
window.playVoice = IMApp.MessageView.playVoice;
window.hideHistoryButton = IMApp.MessageView.hideHistoryBtn;
window.showHistoryButton = IMApp.MessageView.showHistoryBtn;

$(document).ready(function() {
    IMApp.MessageView.init();

    var historyEl = $('#im_history_btn');
    if(hrefTarget.blank() || !hrefTarget.isChrome()){//chrome旧版和IE 需要target="_blank"
        historyEl.attr('target', '_blank');
    }
    //window.open("vanish://vanish/:documentcompleted");

    //下面是模拟的测试数据，就不删除了，这样以后也好继续使用。
    //只注释一下
    // var defMsgMe = {"mtype": "me", "name":"wo","msgtype": 1, "uuid": "1", "avatar": "", "time": "2016-02-03", "content": "defMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMedefMsgMe"},
    // defMsgYou = {"mtype": "other", "name":"ni","msgtype": 1, "uuid": "2", "avatar": "", "time": "2016-02-03", "content": "defMsgYou"},
    // hitMsgs = [], hitMsgs10 = [];
    // for(var i = 0; i < 8; i++){
    //     hitMsgs.push(Math.ceil(Math.random() * 100) % 2 ? defMsgMe:defMsgYou);
    //     hitMsgs10.push(Math.ceil(Math.random() * 100) % 2 ? defMsgMe:defMsgYou);
    // }
    // for(var j = 0; j < 3; j++){
    //     hitMsgs10.push(Math.ceil(Math.random() * 100) % 2 ? defMsgMe:defMsgYou);
    // }
    // window.defMsgMe = defMsgMe;
    // window.defMsgYou = defMsgYou;
    // window.hitMsgs = hitMsgs;
    // window.hitMsgs10 = hitMsgs10;
});
