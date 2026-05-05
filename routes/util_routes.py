from flask import Blueprint, render_template,request,send_from_directory
from parts.functions import download_yt , delete_file
util_routes = Blueprint('util_routes', __name__)

@util_routes.route('/Insta-video-download')
def Insta_video_download():
    return render_template('utils/instad.html')


#used to download for both yt and insta as same library required
@util_routes.route('/ytdownload', methods = ['POST', 'GET'])
def ytdownload():
    url = request.form.get('url')
    if not url:
        return "No URL provided", 400
    url = request.form['url']
    filename=download_yt(url)
    response = send_from_directory('static/download', filename, as_attachment=True)
    delete_file(filename)
    return response

@util_routes.route('/Youtube-video-download')
def Youtube_video_download():
    return render_template('utils/ytd.html')


@util_routes.route('/seo')
def inidev():
    return render_template('utils/indevlopment.html')
@util_routes.route('/ai/social-trend')
def indneojijiv():
    return render_template('utils/indevlopment.html')
@util_routes.route('/ai/fraud-detector')
def innyybudev():
    return render_template('utils/indevlopment.html')
@util_routes.route('/ai/health')
def inidddsev():
    return render_template('utils/indevlopment.html')
@util_routes.route('/ai/img')
def mindooev():
    return render_template('utils/indevlopment.html')
@util_routes.route('/ai/shell')
def shellai():
    return render_template('utils/shellai.html')
@util_routes.route('/shelldownload')
def shellaidownload():
    return  send_from_directory(directory="static/download", path="AI_Shell_Command_Installer.exe", as_attachment=True)
